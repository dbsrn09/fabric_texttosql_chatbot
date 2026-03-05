"""
Views - Chat, API, Power BI
"""
import html
import json
import sqlite3
import traceback
import yaml
import sys
from pathlib import Path
from django.shortcuts import render, redirect
from django.http import JsonResponse, StreamingHttpResponse
from django.views.decorators.csrf import csrf_exempt
from django.conf import settings

project_root = Path(__file__).resolve().parent.parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from core.engine import get_engine
from scripts import chat_db
from scripts.init_chat_db import init_chat_history_db

init_chat_history_db()

def _load_prompts():
    with open(project_root / 'rules' / 'prompt.yaml', 'r', encoding='utf-8') as f:
        return yaml.safe_load(f)

PROMPTS = _load_prompts()

CHAT_CATEGORIES = {
    'production': {
        'label': '생산·품질 관리',
        'welcome_title': '생산·품질 관리',
        'welcome_subtitle': '작업지시, 불량, OCAP, 규격이탈, 부적합, 외주 관련 데이터를 조회하세요.',
        'example_questions': [
            '거래처별 불량률',
            '불량 유형별·발생공정별 건수',
            'OCAP 유형별·상태별 건수와 조치결과명',
            '부서별 평균 처리 시간',
            '외주 품목별 건수와 외주 품목명',
            '규격이탈 발생공정별 건수와 조치결과명',
        ],
    },
    'sales': {
        'label': '영업·거래처 관리',
        'welcome_title': '영업·거래처 관리',
        'welcome_subtitle': '매출, 거래처, VOC, NPO, SOP 관련 데이터를 조회하세요.',
        'example_questions': [
            '거래처별 매출 건수',
            '거래처·VOC 등급별 접수 건수 분포',
            '부서별 매출 합계와 부서명',
            '고객사별 NPO 건수와 고객사명',
            '거래처별 매출 건수와 매출 금액 합계',
            '최근 개정된 SOP 목록',
        ],
    },
    'purchasing': {
        'label': '구매·재고 관리',
        'welcome_title': '구매·재고 관리',
        'welcome_subtitle': '발주, 입출고, 재고, 자재 관련 데이터를 조회하세요.',
        'example_questions': [
            '품목별 입고수량 출고수량 현재고 보여줘',
            '발주 건수 많은 거래처 상위 10개',
            '재고가 안전재고보다 낮은 품목 목록',
            '월별 입출고 건수 추이',
            '사업부별·창고별 현재고 합계',
            '발주일자 기준 월별 발주 건수',
        ],
    },
    'master': {
        'label': '기준정보 관리',
        'welcome_title': '기준정보 관리',
        'welcome_subtitle': '품목, 부서, 협력사, 공정 마스터 데이터를 조회하세요.',
        'example_questions': [
            '협력사별 담당 품목 수와 품목명 목록',
            '부서 목록과 부서별 사용자 수',
            '협력사 품번,거래처 라인별 발주 건수와 발주금액 합계',
            '부서 목록 알려줘',
            '공정별 품목 수',
            '협력사별로 일한 거래처 목록',
        ],
    },
}


def index(request):
    """메인 페이지"""
    return render(request, 'chatbot/index.html')


def chat(request, category='production'):
    """챗봇 페이지 (카테고리별)"""
    if category not in CHAT_CATEGORIES:
        category = 'production'
    return render(request, 'chatbot/chat.html', {
        'chat_category': category,
        'chat_categories': CHAT_CATEGORIES,
    })


def powerbi(request):
    """Power BI 대시보드"""
    return render(request, 'chatbot/powerbi.html')


def db_analysis_page(request):
    """데이터베이스 분석 페이지"""
    return render(request, 'chatbot/db_analysis.html')


@csrf_exempt
def chat_api(request):
    """챗봇 스트리밍 API"""
    if request.method != 'POST':
        return JsonResponse({'error': 'POST required'}, status=405)
    
    try:
        data = json.loads(request.body)
        user_message = data.get('message', '')
        session_id = data.get('session_id')
        category = data.get('category', 'production')
        if category not in CHAT_CATEGORIES:
            category = 'production'

        if not user_message:
            return JsonResponse({'error': 'Message required'}, status=400)

        engine = get_engine()
        if not session_id:
            session_id = chat_db.create_session(category=category)
        try:
            chat_db.save_message(session_id, 'user', user_message)
        except Exception:
            pass
        
        def generate():
            try:
                cache_key = user_message.strip().lower()
                if cache_key in engine.query_cache:
                    yield f"data: {json.dumps({'status': 'progress', 'message': '캐시에서 불러오는 중...'}, ensure_ascii=False)}\n\n"
                    cached = engine.query_cache[cache_key]
                    yield f"data: {json.dumps({'status': 'done', 'response': cached['html'], 'session_id': session_id}, ensure_ascii=False)}\n\n"
                    try:
                        chat_db.save_message(session_id, 'assistant', cached['html'], sql_query=cached.get('query'))
                    except Exception:
                        pass
                    return

                yield f"data: {json.dumps({'status': 'progress', 'message': '분석 중...'}, ensure_ascii=False)}\n\n"
                print(f"\n[QUERY] {user_message}")
                tables = engine.route_query(user_message)
                if not tables:
                    yield f"data: {json.dumps({'status': 'done', 'response': engine.prompts['error_messages']['not_found'], 'session_id': session_id}, ensure_ascii=False)}\n\n"
                    return

                yield f"data: {json.dumps({'status': 'progress', 'message': 'SQL 생성 중...'}, ensure_ascii=False)}\n\n"
                gen_result = engine.generate_sql(user_message, tables)
                sql = gen_result.get('sql') if gen_result else None
                if sql:
                    print(f"[SQL] {sql}")
                if not sql:
                    yield f"data: {json.dumps({'status': 'done', 'response': engine.prompts['error_messages']['not_found'], 'session_id': session_id}, ensure_ascii=False)}\n\n"
                    return

                yield f"data: {json.dumps({'status': 'progress', 'message': '테이블 조회 중...'}, ensure_ascii=False)}\n\n"
                db_result = engine.execute_sql(sql)

                yield f"data: {json.dumps({'status': 'progress', 'message': '답변 생성 중...'}, ensure_ascii=False)}\n\n"
                meta = engine.generate_response_metadata(user_message, sql, db_result)
                assistant_html = engine.build_result_html(meta, db_result, sql, tables=tables)

                if len(engine.query_cache) >= engine.max_cache_size:
                    engine.query_cache.pop(next(iter(engine.query_cache)))
                engine.query_cache[cache_key] = {'html': assistant_html, 'query': sql}

                try:
                    chat_db.save_message(session_id, 'assistant', assistant_html, sql_query=sql)
                    t = (meta.get('title') or '').strip()
                    if t and t != '조회 결과':
                        chat_db.update_session_title_if_new(session_id, t)
                except Exception:
                    pass
                yield f"data: {json.dumps({'status': 'done', 'response': assistant_html, 'session_id': session_id}, ensure_ascii=False)}\n\n"

            except Exception as e:
                err_msg = html.escape(str(e))
                error_html = f'<div class="result-card" style="color:#d73a49;">오류 발생: {err_msg}</div>'
                yield f"data: {json.dumps({'status': 'done', 'response': error_html}, ensure_ascii=False)}\n\n"
        
        response = StreamingHttpResponse(generate(), content_type='text/event-stream')
        response['Cache-Control'] = 'no-cache'
        response['X-Accel-Buffering'] = 'no'
        return response
    
    except Exception as e:
        err = str(e)
        detail = traceback.format_exc() if getattr(settings, 'DEBUG', False) else None
        return JsonResponse({'error': err, 'detail': detail}, status=500)


def get_chat_sessions(request):
    """채팅 세션 목록 (카테고리별)"""
    try:
        category = request.GET.get('category', 'production')
        if category not in CHAT_CATEGORIES:
            category = 'production'
        sessions = chat_db.get_sessions(category=category)
        return JsonResponse({
            'status': 'success',
            'sessions': sessions
        })
    except Exception as e:
        return JsonResponse({'status': 'error', 'error': str(e)}, status=500)


@csrf_exempt
def create_chat_session(request):
    """새 세션 생성 (카테고리 지정)"""
    try:
        category = 'production'
        if request.body:
            try:
                data = json.loads(request.body)
                category = data.get('category', 'production')
            except Exception:
                pass
        if category not in CHAT_CATEGORIES:
            category = 'production'
        session_id = chat_db.create_session(category=category)
        session = chat_db.get_session_info(session_id)
        if session and 'category' not in session:
            session['category'] = category
        return JsonResponse({
            'status': 'success',
            'session': session
        })
    except Exception as e:
        return JsonResponse({'status': 'error', 'error': str(e)}, status=500)


def get_session_messages(request, session_id):
    """세션 메시지 조회"""
    try:
        messages = chat_db.get_session_messages(session_id)
        return JsonResponse({
            'status': 'success',
            'messages': messages
        })
    except Exception as e:
        return JsonResponse({'status': 'error', 'error': str(e)}, status=500)


@csrf_exempt
def delete_chat_session(request, session_id):
    """세션 삭제"""
    try:
        chat_db.delete_session(session_id)
        return JsonResponse({'status': 'success'})
    except Exception as e:
        return JsonResponse({'status': 'error', 'error': str(e)}, status=500)


def get_welcome_message(request):
    """카테고리별 환영 메시지 + 예시 질문"""
    category = request.GET.get('category', 'production')
    if category not in CHAT_CATEGORIES:
        category = 'production'
    cfg = CHAT_CATEGORIES[category]
    lines = [
        '<div class="welcome-card">',
        f'<h2>{cfg["welcome_title"]}</h2>',
        f'<p>{cfg["welcome_subtitle"]}</p>',
        '<div class="example-queries"><h3>예시 질문</h3><ul class="example-list">',
    ]
    for q in cfg['example_questions']:
        esc = q.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;').replace('"', '&quot;')
        lines.append(f'<li data-query="{esc}">' + esc + '</li>')
    lines.append('</ul></div></div>')
    welcome_html = '\n'.join(lines)
    return JsonResponse({
        'status': 'success',
        'message': welcome_html
    })
