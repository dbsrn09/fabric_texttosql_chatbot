# Fabric Text2SQL PoC

ERP/MES 데이터를 **자연어 질문 한 줄**로 조회하는 Text-to-SQL 챗봇과, 동일 데이터를 기간·지표별로 보는 **분석 대시보드**를 하나의 파이프라인으로 구성한 PoC입니다. Microsoft Fabric Warehouse(T-SQL)와 Azure OpenAI를 사용합니다.

---

## 이 프로젝트가 해결하는 것

- **비개발자**가 SQL을 모르더라도 "거래처별 불량률", "최근 12개월 매출 추이"처럼 질문하면 바로 표와 요약을 볼 수 있음.
- **운영·영업·구매** 등 도메인별로 챗봇 예시 질문을 나누어, 원하는 데이터에 빠르게 접근.
- **생성된 SQL**을 접어두었다 펼쳐 볼 수 있어, 담당자가 어떤 쿼리로 조회됐는지 검증 가능.
- **분석 탭**에서는 일일 KPI, 매출·발주·재고·품질 등 미리 정의된 대시보드로 기간 필터만 바꿔가며 확인. 한 번 로드한 화면은 캐시로 재사용해 전환 시 대기 시간을 줄임.

즉, "챗봇으로 자유 질의"와 "대시보드로 정형 지표 확인"을 한 앱에서 함께 쓸 수 있도록 설계했습니다.

---

## 한눈에 보기

진입 화면에서는 **대시보드(분석)** 또는 **챗봇** 중 하나를 선택해 들어갑니다.

![홈 / 진입 화면](docs/assets/screenshots/첫화면.png)

---

## 챗봇: 도메인별 진입과 예시 질문

챗봇은 **생산·품질**, **영업·거래처**, **구매·재고**, **기준정보** 네 가지 카테고리로 나뉩니다. 카테고리마다 환영 문구와 **예시 질문**이 달라서, 사용자가 "뭘 물어볼 수 있지?"를 바로 파악할 수 있도록 했습니다. 예시 질문을 클릭하면 입력창에 그대로 채워지고 전송할 수 있습니다. 왼쪽에는 **대화 기록**이 세션별로 쌓이며, 세션 제목은 첫 번째 답변의 제목으로 자동 갱신됩니다.

![챗봇 – 카테고리별 웰컴과 예시 질문](docs/assets/screenshots/챗봇웰컴.png)

---

## 챗봇: 질문 → 표·요약 답변

사용자가 질문을 보내면, 내부에서 **테이블 선택(라우팅)** → **T-SQL 생성** → **Fabric 실행** → **결과 해석**이 이어집니다. 답변은 **제목**, **한 줄 설명**, **해석(explanation)**과 함께 **테이블**로 전달됩니다. 컬럼명은 스키마 한글 설명과 LLM이 생성한 `column_labels`를 조합해 보여주며, 행이 많을 경우 상위 20건만 먼저 보여주고 "전체 N건" 접기로 나머지를 펼쳐 볼 수 있게 했습니다.

![챗봇 – 질문에 대한 테이블·요약 답변](docs/assets/screenshots/챗봇질문답변.png)

---

## 챗봇: 생성된 SQL 노출

실제로 Fabric에서 실행된 **T-SQL**을 사용자가 확인할 수 있도록, 답변 카드 하단에 "SQL 쿼리 보기" 접기 섹션을 두었습니다. 펼치면 `SELECT ... FROM ... GROUP BY ...` 형태의 쿼리가 그대로 보이므로, 데이터 담당자가 "어떤 조건·어떤 테이블로 나왔는지"를 바로 검증할 수 있습니다.

![챗봇 – 생성된 SQL 쿼리 (접기 펼침)](docs/assets/screenshots/챗봇sql쿼리.png)

---

## 분석 탭: 매출·발주 등 대시보드

분석 탭에서는 **일일 운영 현황**, **작업 실적**, **품질(불량)**, **매출 현황**, **발주 현황**, **재고·입출고** 등 미리 정의된 화면을 메뉴로 선택해 볼 수 있습니다. 각 화면마다 **기간 필터**(최근 3개월·12개월·5년 등)를 두었고, 한 번 로드한 (화면 + 기간) 조합은 **클라이언트 캐시**에 저장해 같은 메뉴·같은 기간으로 다시 전환할 때는 네트워크 요청 없이 바로 렌더링되도록 했습니다.

**매출 현황** 예: 인보이스 기준 매출 건수·금액, 월별 건수·금액 추이 차트.

![분석 – 매출 현황](docs/assets/screenshots/분석-매출현황.png)

**발주 현황** 예: 구매발주 건수·금액, 월별 추이.

![분석 – 발주 현황](docs/assets/screenshots/분석-발주현황.png)

---

## 아키텍처와 파이프라인

챗봇 한 번의 질의는 아래 흐름으로 처리됩니다.

![아키텍처/파이프라인](docs/assets/screenshots/파이프라인.png)

```
[사용자 질문]
      │
      ▼
┌─────────────────────────────────────────────────────────────────┐
│ 1. 컨텍스트 판별 (classifiers)                                    │
│    "그거", "해당", "위에" 등 → 대화 히스토리 최근 10턴만 라우팅/       │
│    SQL 생성에 전달. 없으면 캐시 키로 동일 질문 재사용 가능.            │
└─────────────────────────────────────────────────────────────────┘
      │
      ▼
┌─────────────────────────────────────────────────────────────────┐
│ 2. 테이블 라우팅 (router)                                         │
│    스키마 요약(synonyms·description·value_mapping)만 전달.        │
│    LLM → JSON {"tables": ["TABLE1", "TABLE2"]}.                 │
│    응답 검증: 테이블명이 schemas 키에 있는 것만 사용.                 │
│    실패 시: 전체 테이블 목록 반환(graceful degradation).            │
└─────────────────────────────────────────────────────────────────┘
      │
      ▼
┌─────────────────────────────────────────────────────────────────┐
│ 3. SQL 생성 (sql_generator)                                     │
│    에이전트 YAML + sql_rules YAML + 선택된 테이블 스키마만 주입.     │
│    T-SQL 전용 지시(DATEDIFF, TOP/OFFSET FETCH, 예약어 [PROC] 등).  │
│    Named parameter(:변수) 금지 → 리터럴 또는 상위 N건 제한만.        │
└─────────────────────────────────────────────────────────────────┘
      │
      ▼
┌─────────────────────────────────────────────────────────────────┐
│ 4. LIMIT 정규화 (_normalize_limit)                               │
│    질문에 "상위 N건", "한 건", "1등" 등 없으면 기본 LIMIT 100,       │
│    최대 1000으로 통일. LLM이 임의로 상위 1건만 주는 것 방지.       │
└─────────────────────────────────────────────────────────────────┘
      │
      ▼
┌─────────────────────────────────────────────────────────────────┐
│ 5. 실행 (fabric_client)                                         │
│    T-SQL 예약어 이스케이프(MES.PROC → MES.[PROC]) 후 실행.         │
│    결과 columns/rows/row_count 반환.                             │
└─────────────────────────────────────────────────────────────────┘
      │
      ▼
┌────────────────────────────────────────────────────────────────────┐
│ 6. 출력·메타데이터                                                   │
│    결과를 max_rows(100)·max_cols(30)로 잘라 LLM에 텍스트 전달.         │
│    output_metadata: title, description, explanation, column_labels │
│    build_result_html: 스키마 한글명 + LLM column_labels +            │
│    _fuzzy_column_label(_NAME↔_NM)로 테이블 헤더 통일.                 │
│    행 많을 때 상위 20건 미리보기 + "전체 N건" 접기 섹션.                 │
└────────────────────────────────────────────────────────────────────┘
      │
      ▼
[SSE 스트리밍: progress → done + HTML + session_id]
```

---

## 설계에서 신경 쓴 부분

### 정확도·안전성

- **읽기 전용**: SQL 규칙에서 `select_only`, `deny_update`, `deny_delete`, `deny_insert` 명시. 생성부에서도 SELECT 전용 지시.
- **스키마 검증**: 라우팅 결과 테이블명은 반드시 `schemas` 키에 존재하는 것만 사용. SQL 생성 시 "스키마에 나열된 테이블·컬럼만 사용" 규칙.
- **LIMIT 통제**: 사용자가 건수를 명시하지 않으면 기본 100, 최대 1000으로 정규화해, LLM이 임의로 "상위 1건만" 주는 오동작을 막음.
- **T-SQL 예약어**: `PROC` 등 예약어는 `[PROC]`로 이스케이프해 구문 오류 방지.
- **날짜·숫자 안전 처리**: `TRY_CAST(컬럼 AS DATE)`, `TRY_CAST(컬럼 AS DOUBLE)` 사용. 비정형/문자열 저장 시 Conversion Error 없이 NULL로 제외.
- **조인 키**: SEQ/ID 계열은 `TRY_CAST(... AS DOUBLE)` 또는 Fabric 쪽 FLOAT 비교로 타입 불일치·오류 방지(Power BI API에서 `_join_on_float` 등).
- **Named parameter 금지**: `:변수` 미지원 환경을 전제로, 리터럴 또는 상위 N건 제한만 사용하도록 프롬프트에 명시.

### 성능·최적화

- **질의 캐시**: 동일 질문(공백 정규·소문자 키)에 대해 라우팅~~실행~~출력 결과를 메모리 캐시(max 100건, FIFO eviction). 캐시 히트 시 "캐시에서 불러오는 중..." 후 즉시 완료.
- **라우팅 토큰 절감**: 전체 DDL이 아니라 테이블별 description + synonyms + value_mapping만 LLM에 전달.
- **SQL 생성 컨텍스트**: 선택된 테이블 스키마만 주입해 토큰 사용량 관리.
- **결과 크기 제한**: LLM에 넘기는 결과 텍스트는 max_rows=100, max_cols=30로 제한.
- **Temperature 0**: 라우팅·SQL 생성·메타데이터는 결정론적 동작을 위해 0 사용.
- **분석 탭 캐시**: 엔드포인트·기간(months) 조합별로 클라이언트에서 응답을 캐시해, 같은 메뉴·같은 기간 재선택 시 재요청 없이 표시.

### UX·제품

- **도메인별 카테고리**: 생산·품질, 영업·거래처, 구매·재고, 기준정보. 카테고리별 환영 문구와 예시 질문으로 진입 장벽 완화.
- **세션별 히스토리**: SQLite에 세션·메시지·SQL 저장. 세션 제목은 첫 응답 메타데이터의 title로 자동 갱신(기본 "새 채팅"일 때만).
- **진행 상태 스트리밍**: SSE로 "분석 중" → "SQL 생성 중" → "테이블 조회 중" → "답변 생성 중" → "done" 순서 전달.
- **테이블 표시**: 셀 포맷(정수/소수/날짜) 통일, 한글 컬럼명(스키마 description + LLM column_labels + _NAME/_NM 퍼지 매칭), 상위 20건 미리보기 + "전체 N건" 접기.
- **SQL 접기 섹션**: 생성된 쿼리를 접어두었다가 필요 시 펼쳐 볼 수 있도록 구성.

### 데이터·비즈니스 로직

- **비율 지표**: "률", "비율" 등이 질문에 포함되면 건수/합계가 아니라 나눗셈으로 계산하도록 SQL 규칙에 명시.
- **처리 시간**: "처리 시간·처리일수·평균 처리"는 업무 시작~종료 시각 차이로 계산. 마스터의 INS_DATE·LAST_DATE는 사용하지 않도록 오케스트레이터에 명시.
- **날짜 형식 이원화**: YYYYMMDD(8자리)와 YYYY-MM-DD(10자리)를 스키마·규칙에서 구분해 SUBSTR/변환 규칙 명시.
- **다중 테이블 집계**: 여러 테이블 집계 시 "테이블별로 먼저 집계 후 조인" 패턴을 우선하도록 가이드.

---

## YAML 기반 설정과 회사 데이터 분리

이 PoC는 ERP/MES 도메인으로 설계되었으며, 레포에는 **스키마·데이터 대신 YAML 기반 구조와 설계만 담았습니다**.  
아래와 같이 **YAML 설정만으로 Text-to-SQL 파이프라인 전반을 제어**하도록 구조를 잡았습니다.

- 에이전트 YAML (`agents/*.yaml`):  
라우팅·SQL 생성 에이전트의 역할, 입력/출력 형식, 실패 시 폴백 전략 등을 정의합니다.
- 규칙 YAML (`rules/sql_rules.yaml`, `rules/prompt.yaml`):  
SELECT-only, LIMIT 규칙, 날짜 처리, 조인 패턴, 에러 메시지 등 **LLM이 따라야 할 SQL 작성 규칙**을 정의합니다.
- 스키마 YAML (`schemas/*_table_schema.yaml`):  
테이블의 한글 설명, 컬럼 설명, synonyms, value_mapping을 정의해  
사용자의 자연어 질문만 보고도 "어떤 테이블/컬럼을 써야 하는지"를 **YAML 기준으로 라우팅**할 수 있게 합니다.

아래는 더미 테이블에 대한 스키마 YAML 예시입니다.

```yaml
# 예시: 판매 실적 테이블 스키마 (더미)
table_name: SALES_ORDER
description: 일별·거래처별 판매 실적을 저장하는 테이블

columns:
  - name: ORDER_DATE
    type: DATE
    description: 주문 일자 (YYYY-MM-DD)

  - name: CUSTOMER_NAME
    type: STRING
    description: 거래처명

  - name: AMOUNT
    type: DECIMAL(18,2)
    description: 매출 금액

features:
  synonyms:
    - 판매
    - 매출
    - 주문
    - 거래처별 매출
  value_mapping:
    CUSTOMER_NAME:
      - key: "삼성"
        synonyms: ["삼성전자", "삼성", "SAMSUNG"]
```

실제 운영 환경에서는 위와 같은 YAML을 **테이블별로 정의**해 두고,  
챗봇은 "스키마 YAML → 테이블 라우팅 → SQL 규칙 YAML → 최종 T-SQL 생성" 순서로 동작합니다.  
즉, **회사 고유의 스키마·데이터는 레포 밖에 두면서도, YAML 설계만으로 전체 Text-to-SQL 흐름을 제어**하도록 구현했습니다.

---

## 스키마와 라우팅

- **테이블 스키마**: `schemas/*_table_schema.yaml` 48개. 테이블별 `description`, `columns`(name/type/description), `features`(synonyms), `value_mapping` 정의.
- **라우팅 요약**: `_build_route_summary`가 각 테이블마다 description + features의 synonyms + columns의 description을 모아 자연어 용어 집합만 LLM에 전달. 전체 컬럼 리스트나 DDL은 라우팅 단계에서 사용하지 않음.
- **협력사·거래처 동시 질의**: 한 테이블에 둘 다 매핑되지 않을 수 있으므로, "연결 가능한 중간 테이블(작업지시·주문 등)도 후보에 포함할 것"을 라우터 프롬프트에 포함.

---

## Power BI 스타일 API와 DB 분석

- **Power BI API** (`powerbi_api.py`): 일일 KPI, 작업/품질/외주/거래처/재고/매출 등 다수 엔드포인트. 기간(months) 파라미터, 테이블·컬럼 존재 여부 확인 후 쿼리.
- **안전한 날짜/조인**: `_safe_date_where`, `_to_date`, `_join_on_float`, `_pick_column` 등으로 스키마 차이 흡수. TRY_CAST 기반으로 비정형 날짜/숫자 처리.
- **DB 분석 페이지**: Fabric `INFORMATION_SCHEMA`로 테이블 목록·행 수·컬럼 목록·TOP 1 샘플 조회. 행 수 기준 정렬로 데이터 규모를 한눈에 파악.

---

## 기술 스택


| 구분        | 기술                                                          |
| --------- | ----------------------------------------------------------- |
| 백엔드       | Python 3.11+, Django 5.x                                    |
| LLM       | Azure OpenAI (Chat Completions), temperature 0 (라우팅/SQL/메타) |
| 데이터 웨어하우스 | Microsoft Fabric (T-SQL), ODBC Driver 18 for SQL Server     |
| 로컬 저장     | SQLite (채팅 세션·메시지·SQL: `data/chat_history.db`)              |
| 설정        | YAML(프롬프트, SQL 규칙, 에이전트, 스키마), `.env`(API·Fabric 접속)        |


---

## 프로젝트 구조

```
project/
├── README.md
├── .gitignore
├── fabric_text2sql/
│   ├── agents/           # LLM 역할·규칙 (라우팅은 prompt.yaml, SQL은 여기+orchestrator)
│   │   ├── text2sql_orchestrator.yaml
│   │   └── sql_generator_agent.yaml
│   ├── core/
│   │   ├── engine.py     # 파이프라인: 라우팅·SQL생성·LIMIT정규화·실행·메타·HTML 조립
│   │   ├── fabric_client.py
│   │   ├── utils.py      # extract_json, get_kst_now 등
│   │   └── classifiers.py  # 컨텍스트 필요 여부(대화 참조 키워드)
│   ├── rules/
│   │   ├── prompt.yaml   # router/output_generator/output_metadata/error_messages
│   │   └── sql_rules.yaml  # safe_mode, limit_rule, date_rule, style_guidelines
│   ├── schemas/         # 48개 테이블 스키마 (description, columns, features, value_mapping)
│   ├── scripts/
│   │   ├── init_chat_db.py
│   │   └── chat_db.py    # 세션 CRUD, 메시지 저장, 제목 갱신
│   ├── data/            # 런타임 (미커밋)
│   ├── web/
│   │   ├── config/
│   │   ├── chatbot/      # views, powerbi_api, db_analyzer, 템플릿, static
│   │   └── manage.py
│   ├── fabric_data.py   # Fabric 연결 예제 (env 기반)
│   └── requirements.txt
```

---

## 에러 처리와 방어 로직

- **LLM 응답 파싱**: `extract_json`으로 마크다운 코드블록 제거 후 첫 `{...}` 구간만 추출. 깊이 카운트로 중첩 JSON까지 처리.
- **라우팅/SQL 실패**: 라우팅 실패 시 전체 테이블 목록으로 폴백. SQL 미생성 시 "조회 불가" 안내.
- **0건 결과**: output_metadata에서 "조인 조건·데이터 기간·조건 부합 데이터 없음" 등 가능한 이유를 explanation으로 요청.
- **API/429**: 인증·할당량 오류 시 로그 메시지로 구분해 출력.

---

## 데모 영상

---

## 향후 계획

- Fabric 인증 확장 (서비스 계정·관리 ID)
- SQL 실행 타임아웃·재시도 정책
- 스키마/규칙 버전에 따른 캐시 무효화
- Power BI 리포트 임베드 및 권한 정리

