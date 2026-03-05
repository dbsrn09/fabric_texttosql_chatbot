import os
import re
from datetime import datetime, date
import yaml
import json
import html
from pathlib import Path
from openai import AzureOpenAI
from dotenv import load_dotenv

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.utils import extract_json

_env_path = Path(__file__).resolve().parent.parent / '.env'
load_dotenv(_env_path)

class Text2SQLEngine:
    def __init__(self, project_root=None):
        self.project_root = Path(project_root or Path(__file__).resolve().parent.parent)

        self.client = AzureOpenAI(
            api_key=os.getenv('AZURE_OPENAI_KEY'),
            api_version=os.getenv('AZURE_OPENAI_API_VERSION'),
            azure_endpoint=os.getenv('AZURE_OPENAI_ENDPOINT')
        )
        self.deployment = os.getenv('AZURE_OPENAI_DEPLOYMENT')

        self.query_cache = {}
        self.max_cache_size = 100

        self._load_configs()
        print(f"[INIT] Text2SQL 엔진 시작 (테이블 {len(self.schemas)}개 로드)")

    def _load_configs(self):
        base = self.project_root
        self.sql_agent = self._load_yaml(base / 'agents' / 'sql_generator_agent.yaml')
        self.orchestrator = self._load_yaml(base / 'agents' / 'text2sql_orchestrator.yaml')
        self.sql_rules = self._load_yaml(base / 'rules' / 'sql_rules.yaml')
        self.prompts = self._load_yaml(base / 'rules' / 'prompt.yaml')

        self.schemas = {}
        for f in (base / 'schemas').glob('*_table_schema.yaml'):
            schema = self._load_yaml(f)
            self.schemas[schema['table']] = schema

    def _load_yaml(self, path):
        with open(path, 'r', encoding='utf-8') as f:
            return yaml.safe_load(f)

    def _call_llm(self, system, user, temp=None, messages=None):
        temp = temp or self.prompts['settings']['temperature']
        if messages:
            msg_list = messages
        else:
            msg_list = [
                {"role": "system", "content": system},
                {"role": "user", "content": user}
            ]
        try:
            response = self.client.chat.completions.create(
                model=self.deployment,
                messages=msg_list,
                temperature=temp,
                timeout=60
            )
            return extract_json(response.choices[0].message.content)
        except Exception as e:
            error_msg = str(e).lower()
            if 'authentication' in error_msg or 'api key' in error_msg or '401' in error_msg:
                print(f"[ERROR] AZURE API KEY 오류")
            elif 'quota' in error_msg or '429' in error_msg:
                print(f"[ERROR] RATE LIMIT 초과")
            else:
                print(f"[ERROR] LLM 호출 실패")
            raise

    def _call_llm_text(self, system, user, temp=None):
        """LLM 호출 후 JSON 파싱 없이 원문 그대로 반환 (출력 생성용)."""
        temp = temp or self.prompts['settings']['temperature']
        try:
            response = self.client.chat.completions.create(
                model=self.deployment,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": user}
                ],
                temperature=temp,
                timeout=90
            )
            return (response.choices[0].message.content or "").strip()
        except Exception as e:
            print(f"[ERROR] LLM 출력 생성 실패: {e}")
            raise

    def _result_to_text(self, columns, rows, max_rows=100, max_cols=30):
        """쿼리 결과를 LLM에 넘길 수 있는 텍스트로 변환."""
        cols = columns[:max_cols] if columns else []
        rws = rows[:max_rows] if rows else []
        lines = ["컬럼: " + ", ".join(str(c) for c in cols)]
        for i, row in enumerate(rws):
            cells = row[:max_cols] if len(row) > max_cols else row
            lines.append(f"행{i+1}: " + ", ".join(str(c) if c is not None else "" for c in cells))
        return "\n".join(lines)

    def generate_response_from_result(self, query, sql, db_result):
        """쿼리 결과(값)만 LLM에 넘겨 최종 출력(HTML) 생성. 포맷은 LLM이 결정."""
        out_cfg = self.prompts.get('output_generator', {})
        system = out_cfg.get('system_template', '')
        user_tpl = out_cfg.get('user_template', '')
        max_rows = out_cfg.get('max_rows', 100)
        if not system or not user_tpl:
            return '<p>출력 생성 설정이 없습니다.</p>'

        if not db_result.get('success'):
            return self.prompts['error_messages']['query_error'].replace('{error}', db_result.get('error', '알 수 없는 오류'))

        columns = db_result.get('columns', [])
        rows = db_result.get('rows', [])
        row_count = db_result.get('row_count', 0)

        result_data = self._result_to_text(columns, rows, max_rows=max_rows)
        user = user_tpl.replace("{user_query}", query)\
            .replace("{sql}", sql)\
            .replace("{columns}", ", ".join(columns))\
            .replace("{row_limit}", str(min(len(rows), max_rows)))\
            .replace("{result_data}", result_data)

        try:
            return self._call_llm_text(system, user)
        except Exception:
            if row_count == 0:
                return "<p>조건에 맞는 데이터가 없습니다.</p>"
            return "<p>답변 생성 중 오류가 발생했습니다.</p>"

    def generate_response_metadata(self, query, sql, db_result):
        """LLM에 결과만 넘겨 JSON {title, description, explanation} 반환. 고정 레이아웃용."""
        cfg = self.prompts.get('output_metadata', {})
        system = cfg.get('system_template', '')
        user_tpl = cfg.get('user_template', '')
        max_rows = self.prompts.get('output_generator', {}).get('max_rows', 100)
        if not system or not user_tpl:
            return {'title': '조회 결과', 'description': '', 'explanation': ''}

        if not db_result.get('success'):
            return {'title': '조회 오류', 'description': db_result.get('error', '오류'), 'explanation': ''}

        columns = db_result.get('columns', [])
        rows = db_result.get('rows', [])
        result_data = self._result_to_text(columns, rows, max_rows=max_rows)
        user = user_tpl.replace("{user_query}", query)\
            .replace("{columns}", ", ".join(columns))\
            .replace("{row_limit}", str(min(len(rows), max_rows)))\
            .replace("{result_data}", result_data)

        try:
            raw = self._call_llm_text(system, user)
            json_str = extract_json(raw)
            parsed = json.loads(json_str) if isinstance(json_str, str) and json_str.strip().startswith('{') else None
            if isinstance(parsed, dict):
                title = (parsed.get('title') or '').strip()
                desc = (parsed.get('description') or '').strip()
                expl = (parsed.get('explanation') or '').strip()
                col_labels = parsed.get('column_labels')
                if isinstance(col_labels, dict):
                    pass
                else:
                    col_labels = {}
                return {
                    'title': title or '조회 결과',
                    'description': desc,
                    'explanation': expl,
                    'column_labels': col_labels
                }
        except Exception:
            pass
        return {'title': '조회 결과', 'description': '', 'explanation': '', 'column_labels': {}}

    def _format_cell(self, value):
        """테이블 셀 표시용 포맷: 수는 정수/소수 규칙, 날짜/시간 파싱 가능하면 날짜만, 아니면 원본."""
        if value is None:
            return ''
        if isinstance(value, int):
            return str(value)
        if isinstance(value, (date, datetime)):
            return value.strftime('%Y-%m-%d')
        try:
            n = float(value) if not isinstance(value, float) else value
        except (TypeError, ValueError):
            s = str(value).strip()
            try:
                dt = datetime.fromisoformat(s.replace('Z', '+00:00'))
                return dt.strftime('%Y-%m-%d')
            except (ValueError, TypeError):
                return s
        if n == int(n):
            return str(int(n))
        return str(round(n, 2))

    def _build_table_html(self, columns, rows, max_rows=None, column_labels=None):
        if not columns:
            return '<p>데이터가 없습니다.</p>'
        labels = column_labels or {}
        rws = rows[:max_rows] if max_rows else rows
        parts = ['<div class="table-wrapper"><table class="data-table"><thead><tr>']
        for c in columns:
            display = labels.get(c) or labels.get(c.upper()) or self._fuzzy_column_label(c, labels) or c
            parts.append(f'<th>{html.escape(str(display))}</th>')
        parts.append('</tr></thead><tbody>')
        for row in rws:
            parts.append('<tr>')
            for cell in row:
                display = self._format_cell(cell)
                if display == '':
                    parts.append('<td></td>')
                else:
                    parts.append(f'<td>{html.escape(display)}</td>')
            parts.append('</tr>')
        parts.append('</tbody></table></div>')
        return ''.join(parts)

    def _column_labels_from_tables(self, tables):
        out = {}
        for t in (tables or []):
            if t not in self.schemas:
                continue
            for col in self.schemas[t].get('columns', []):
                name = col.get('name')
                if name:
                    out[name] = col.get('description') or name
        return out

    def _fuzzy_column_label(self, column_name, labels):
        if not column_name or not labels:
            return None
        c = str(column_name)
        if c.endswith('_NAME') and (c[:-5] + '_NM') in labels:
            return labels[c[:-5] + '_NM']
        if c.endswith('_NM') and (c[:-3] + '_NAME') in labels:
            return labels[c[:-3] + '_NAME']
        return None

    def build_result_html(self, meta, db_result, sql, tables=None):
        raw_title = (meta.get('title') or '').strip()
        title = html.escape(raw_title or '조회 결과')
        desc = html.escape(meta.get('description', ''))
        expl = html.escape(meta.get('explanation', ''))

        if not db_result.get('success'):
            err = html.escape(db_result.get('error', '오류'))
            return f'<div class="result-card"><h3 class="result-title error">조회 오류</h3><p>{err}</p></div>'

        columns = db_result.get('columns', [])
        rows = db_result.get('rows', [])
        row_count = len(rows)
        preview_rows = 20
        column_labels = dict(self._column_labels_from_tables(tables))
        for k, v in (meta.get('column_labels') or {}).items():
            if k and v:
                column_labels[k] = str(v).strip()
        table_preview = self._build_table_html(columns, rows, max_rows=preview_rows, column_labels=column_labels)

        sql_section = self.prompts['response_templates']['sql_section'].replace("{sql}", html.escape(sql))

        desc_block = f'<p class="result-desc">{desc}</p>' if desc.strip() else ''
        expl_block = f'<p class="result-explanation">{expl}</p>' if expl.strip() else ''
        card = f'''<div class="result-card">
<h2 class="result-title">{title}</h2>
{desc_block}
{expl_block}
<div class="result-table-section">
{table_preview}
</div>'''
        if row_count > preview_rows:
            full_table = self._build_table_html(columns, rows, column_labels=column_labels)
            card += f'''
<div class="collapsible-section">
<button type="button" class="collapsible-btn" onclick="toggleCollapse(this)">
<span class="toggle-icon">▶</span> 전체 데이터 보기 ({row_count}건)
</button>
<div class="collapsible-content">{full_table}</div>
</div>'''
        card += '\n' + sql_section + '\n</div>'
        return card

    def _build_route_summary(self, schema):
        """라우팅용 테이블 요약: description, synonyms(자연어 전부), value_mapping만 사용."""
        desc = (schema.get('description') or '').strip()
        terms = set()
        # features에서 synonyms 수집 (전부)
        for f in (schema.get('features') or []):
            if not isinstance(f, dict):
                continue
            syns = f.get('synonyms')
            if isinstance(syns, list):
                for s in syns:
                    if s and isinstance(s, str):
                        terms.add(s.strip())
            elif isinstance(syns, str) and syns.strip():
                terms.add(syns.strip())
        # columns에서 description 수집 (features에 없는 컬럼의 자연어 포함)
        for c in (schema.get('columns') or []):
            if isinstance(c, dict) and c.get('description'):
                d = (c.get('description') or '').strip()
                if d:
                    terms.add(d)
        return {
            'description': desc,
            'synonyms': sorted(terms) if terms else [],
            'value_mapping': schema.get('value_mapping') if schema.get('value_mapping') is not None else {}
        }

    def route_query(self, query, conversation_history=None):
        summary = {}
        for name, schema in self.schemas.items():
            summary[name] = self._build_route_summary(schema)

        system_template = self.prompts['router']['system_template']
        system = system_template.replace("{schema_summary}", yaml.dump(summary, allow_unicode=True, default_flow_style=False))

        if conversation_history and len(conversation_history) > 0:
            messages = [{"role": "system", "content": system}]
            messages.extend(conversation_history)
            
            user_msg = self.prompts['router']['user_template'].replace("{user_query}", query)
            messages.append({"role": "user", "content": user_msg})
            
            try:
                result = json.loads(self._call_llm(None, None, messages=messages))
                tables = [t for t in result.get('tables', []) if t in self.schemas]
                if tables:
                    return tables
            except Exception:
                pass
        else:
            user = self.prompts['router']['user_template'].replace("{user_query}", query)
            try:
                llm_res = self._call_llm(system, user)
                result = json.loads(llm_res) if isinstance(llm_res, str) else llm_res
                tables = [t for t in result.get('tables', []) if t in self.schemas]
                if tables:
                    return tables
            except Exception:
                pass
        return list(self.schemas.keys())

    def generate_sql(self, query, tables, conversation_history=None):
        if not tables:
            return {'sql': None, 'explanation': ''}
        sections = [
            "=" * 80, "SQL GENERATOR AGENT", "=" * 80,
            yaml.dump(self.sql_agent, allow_unicode=True, default_flow_style=False),
            "\n" + "=" * 80, "SQL 규칙", "=" * 80,
            yaml.dump(self.sql_rules, allow_unicode=True, default_flow_style=False),
            "\n" + "=" * 80, "스키마", "=" * 80
        ]
        for table in tables:
            if table in self.schemas:
                sections.append(f"\n### {table} ###")
                sections.append(yaml.dump(self.schemas[table], allow_unicode=True, default_flow_style=False))
        
        system = "\n".join(sections)
        rules = self.orchestrator.get('응답_생성_규칙', {}).get('SQL_생성_프롬프트', {})
        
        user = self.prompts['sql_generator']['user_template']\
            .replace("{user_query}", query)\
            .replace("{instruction}", rules.get('지시사항', ''))\
            .replace("{response_format_desc}", rules.get('응답_형식_설명', ''))

        if conversation_history and len(conversation_history) > 0:
            messages = [{"role": "system", "content": system}]
            messages.extend(conversation_history)
            messages.append({"role": "user", "content": user})
            try:
                llm_res = self._call_llm(None, None, messages=messages)
                return json.loads(llm_res) if isinstance(llm_res, str) else llm_res
            except Exception as e:
                return {'sql': None, 'explanation': f"SQL 생성 오류: {str(e)}"}
        try:
            llm_res = self._call_llm(system, user)
            return json.loads(llm_res) if isinstance(llm_res, str) else llm_res
        except Exception as e:
            return {'sql': None, 'explanation': f"SQL 생성 오류: {str(e)}"}

    def _normalize_limit(self, user_query, sql):
        """질문에 상위 N건·한 건 등이 없으면 LIMIT을 기본값으로 통일해 임의로 상위 1건만 나오지 않게 함."""
        try:
            limit_rule = (self.sql_rules.get('sql_rules') or {}).get('globals', {}).get('limit_rule', {})
            default_limit = int(limit_rule.get('default_limit', 100))
            max_limit = int(limit_rule.get('max_limit', 1000))
        except (TypeError, ValueError):
            default_limit, max_limit = 100, 1000

        q = (user_query or '').strip().lower()
        # 질문에 "상위 N건", "한 건", "1등", "top N" 등이 있으면 생성된 LIMIT 유지(단 max_limit 초과 시만 보정)
        if re.search(r'상위\s*\d*\s*건|한\s*건|1\s*건|상위\s*\d+|top\s*\d+|1등|\d+건\s*만|\d+개\s*만', q):
            # 사용자가 건수를 명시한 경우: LIMIT은 유지하되 max_limit 초과만 보정
            def cap(m):
                try:
                    n = int(m.group(1))
                    return f'LIMIT {min(n, max_limit)}'
                except (IndexError, ValueError):
                    return m.group(0)
            return re.sub(r'\bLIMIT\s+(\d+)(?:\s+OFFSET\s+\d+)?', cap, sql, flags=re.IGNORECASE)
        # 질문에 건수 미명시: LIMIT을 기본값으로 통일
        effective = min(default_limit, max_limit)
        if re.search(r'\bLIMIT\s+\d+', sql, re.IGNORECASE):
            return re.sub(r'\bLIMIT\s+\d+(?:\s+OFFSET\s+\d+)?', f'LIMIT {effective}', sql, flags=re.IGNORECASE)
        # LIMIT 없으면 끝에 추가 (마지막 ; 직전 또는 끝)
        if 'LIMIT' not in sql.upper():
            sql = sql.rstrip().rstrip(';') + f' LIMIT {effective};'
        return sql

    def _escape_tsql_reserved(self, sql):
        """T-SQL 예약어 테이블명을 대괄호로 감싸서 구문 오류 방지 (예: MES.PROC → MES.[PROC])."""
        if not sql or not sql.strip():
            return sql
        # PROC는 PROCEDURE 약자로 예약어이므로 식별자로만 사용되도록 처리
        for schema in ("MES", "ERP", "KIS", "AZELEA"):
            sql = sql.replace(f"{schema}.PROC", f"{schema}.[PROC]")
        return sql

    def execute_sql(self, sql):
        from core.fabric_client import execute_sql as fabric_execute_sql
        sql = self._escape_tsql_reserved(sql)
        return fabric_execute_sql(sql)

    def process_query(self, query, conversation_history=None):
        print(f"\n[QUERY] {query}")
        needs_context = False
        filtered_history = None
        if conversation_history and len(conversation_history) > 0:
            from core.classifiers import check_context_needed
            needs_context = check_context_needed(self._call_llm, query, conversation_history)
            if needs_context:
                filtered_history = conversation_history[-10:]

        if not needs_context:
            cache_key = query.strip().lower()
            if cache_key in self.query_cache:
                print(f"[CACHE] 캐시 사용")
                return self.query_cache[cache_key]

        tables = self.route_query(query, filtered_history if needs_context else None)
        if not tables:
            return {'html': self.prompts['error_messages']['not_found'], 'query': None}

        result = self.generate_sql(query, tables, filtered_history if needs_context else None)
        if not result.get('sql'):
            print(f"[ERROR] SQL 생성 실패")
            return {'html': self.prompts['error_messages']['not_found'], 'query': None}

        sql = result['sql']
        sql = self._normalize_limit(query, sql)
        print(f"[SQL] {sql}")

        db_result = self.execute_sql(sql)
        html = self.generate_response_from_result(query, sql, db_result)

        sql_section_template = self.prompts['response_templates']['sql_section']
        sql_section = sql_section_template.replace("{sql}", sql)
        if html.strip().startswith('<div'):
            final_html = html + '\n' + sql_section
        else:
            final_html = '<div class="result-card">' + html + '</div>\n' + sql_section
        response = {'html': final_html, 'query': sql}

        if not needs_context:
            if len(self.query_cache) >= self.max_cache_size:
                self.query_cache.pop(next(iter(self.query_cache)))
            self.query_cache[cache_key] = response

        return response

_engine = None

def get_engine(project_root=None):
    global _engine
    if _engine is None:
        _engine = Text2SQLEngine(project_root)
    return _engine