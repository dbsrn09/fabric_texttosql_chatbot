"""
Power BI API - 전체 페이지 완성
"""
import traceback
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from pathlib import Path

project_root = Path(__file__).resolve().parent.parent.parent

def _get_conn():
    from core.fabric_client import get_connection
    return get_connection()

def _get_table_columns(cursor, table: str, schema: str = 'MES') -> set[str]:
    try:
        cursor.execute(
            "SELECT COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA = ? AND TABLE_NAME = ?",
            (schema, table)
        )
        return {row[0] for row in cursor.fetchall()}
    except Exception:
        return set()


def _pick_column(columns: set[str], candidates: list[str]) -> str | None:
    for c in candidates:
        if c in columns:
            return c
    return None


def _safe_date_where(col: str) -> str:
    return f"{col} IS NOT NULL AND LTRIM(RTRIM(ISNULL({col},''))) != '' AND TRY_CAST(LTRIM(RTRIM({col})) AS DATE) IS NOT NULL"

def _to_date(col: str) -> str:
    return f"TRY_CAST(LTRIM(RTRIM({col})) AS DATE)"


def _join_on_float(left: str, right: str) -> str:
    return f"TRY_CAST({left} AS FLOAT) = TRY_CAST({right} AS FLOAT)"


def _table_exists(cursor, table_name: str, schema: str = 'MES') -> bool:
    try:
        cursor.execute(
            "SELECT 1 FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_SCHEMA = ? AND TABLE_NAME = ?",
            (schema, table_name)
        )
        return cursor.fetchone() is not None
    except Exception:
        return False


def _safe_date_expr(col: str, use_try_cast: bool = False) -> str:
    """날짜 컬럼을 DATE로 해석 (VIEW 등 비정형 데이터용은 use_try_cast=True)"""
    if use_try_cast:
        return f"TRY_CAST(LTRIM(RTRIM({col})) AS DATE)"
    return _to_date(col)


def _to_date_bi(col: str) -> str:
    """BI 테이블용: 정수형 YYYYMMDD(예: 20150622) 컬럼을 DATE로 변환. 매출/입출고 CSV가 8자리 숫자로 저장됨."""
    return _to_date(f"cast({col} as varchar)")

@csrf_exempt
def get_daily_kpis(request):
    """KPI + 비교 분석 (기간 필터 반영)"""
    try:
        conn = _get_conn()
        cursor = conn.cursor()
        cursor.execute("SELECT TABLE_NAME FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_SCHEMA = 'MES' AND TABLE_NAME IN ('RUNSHEET','BADNESS','OUTSOURCE','RUNSHEET_RESULT')")
        tables = {row[0] for row in cursor.fetchall()}
        if 'RUNSHEET' not in tables:
            conn.close()
            return JsonResponse({'status': 'error', 'error': 'RUNSHEET 테이블 없음'}, status=503)
        months = request.GET.get("months")
        try:
            months_n = int(months) if months else 6
        except Exception:
            months_n = 6
        days = months_n * 30

        outsource_cols = _get_table_columns(cursor, "OUTSOURCE")
        outsource_date_col = _pick_column(outsource_cols, ["INS_DATE", "REQ_DLV_DATE", "ORDER_DATE"])
        
        cursor.execute("SELECT COUNT(*) FROM MES.RUNSHEET")
        total_works = cursor.fetchone()[0]
        
        cursor.execute(f"SELECT COUNT(*) FROM MES.RUNSHEET WHERE {_safe_date_where('ORDER_DATE')} AND {_to_date('ORDER_DATE')} >= (DATEADD(day, -?, CAST(GETDATE() AS DATE)))", (days,))
        recent_works = cursor.fetchone()[0]
        
        cursor.execute(
            f"SELECT COUNT(*) FROM MES.RUNSHEET WHERE {_safe_date_where('ORDER_DATE')} AND {_to_date('ORDER_DATE')} >= (DATEADD(day, -?, CAST(GETDATE() AS DATE))) AND {_to_date('ORDER_DATE')} < (DATEADD(day, -?, CAST(GETDATE() AS DATE)))",
            (days * 2, days)
        )
        previous_works = cursor.fetchone()[0]
        works_change = ((recent_works - previous_works) / previous_works * 100) if previous_works > 0 else 0
        
        cursor.execute("SELECT COUNT(*) FROM MES.BADNESS")
        total_defects = cursor.fetchone()[0]
        
        badness_cols = _get_table_columns(cursor, "BADNESS")
        badness_date_col = _pick_column(badness_cols, ["INS_DATE", "BADNESS_DATE", "REG_DATE", "CREATED_AT"])
        if badness_date_col:
            cursor.execute(f"SELECT COUNT(*) FROM MES.BADNESS WHERE {_safe_date_where(badness_date_col)} AND {_to_date(badness_date_col)} >= (DATEADD(day, -?, CAST(GETDATE() AS DATE)))", (days,))
            recent_defects = cursor.fetchone()[0]
            cursor.execute(
                f"SELECT COUNT(*) FROM MES.BADNESS WHERE {_safe_date_where(badness_date_col)} AND {_to_date(badness_date_col)} >= (DATEADD(day, -?, CAST(GETDATE() AS DATE))) AND {_to_date(badness_date_col)} < (DATEADD(day, -?, CAST(GETDATE() AS DATE)))",
                (days * 2, days)
            )
            previous_defects = cursor.fetchone()[0]
        else:
            recent_defects = total_defects
            previous_defects = total_defects

        defects_change = ((recent_defects - previous_defects) / previous_defects * 100) if previous_defects > 0 else 0
        
        cursor.execute("SELECT COUNT(*) FROM MES.OUTSOURCE")
        total_outsource = cursor.fetchone()[0]
        
        if outsource_date_col:
            cursor.execute(f"SELECT COUNT(*) FROM MES.OUTSOURCE WHERE {_safe_date_where(outsource_date_col)} AND {_to_date(outsource_date_col)} >= (DATEADD(day, -?, CAST(GETDATE() AS DATE)))", (days,))
            recent_outsource = cursor.fetchone()[0]
            cursor.execute(
                f"SELECT COUNT(*) FROM MES.OUTSOURCE WHERE {_safe_date_where(outsource_date_col)} AND {_to_date(outsource_date_col)} >= (DATEADD(day, -?, CAST(GETDATE() AS DATE))) AND {_to_date(outsource_date_col)} < (DATEADD(day, -?, CAST(GETDATE() AS DATE)))",
                (days * 2, days)
            )
            previous_outsource = cursor.fetchone()[0]
        else:
            recent_outsource = total_outsource
            previous_outsource = total_outsource

        outsource_change = ((recent_outsource - previous_outsource) / previous_outsource * 100) if previous_outsource > 0 else 0
        
        runsheet_cols = _get_table_columns(cursor, "RUNSHEET")
        status_col = _pick_column(runsheet_cols, ["STATUS", "RUNSHEET_STATUS", "STATE"])
        if status_col:
            cursor.execute(f"SELECT CAST(SUM(CASE WHEN [{status_col}] = 1 THEN 1 ELSE 0 END) AS FLOAT) / NULLIF(COUNT(*),0) * 100 FROM MES.RUNSHEET")
            completion_rate = cursor.fetchone()[0] or 0
        else:
            completion_rate = 0
        
        cursor.execute("SELECT COUNT(*) FROM MES.RUNSHEET_RESULT")
        total_results = cursor.fetchone()[0]
        defect_rate = (total_defects / total_results * 100) if total_results > 0 else 0
        
        cursor.execute(f"""
            SELECT AVG(DATEDIFF(day, {_to_date('ORDER_DATE')}, {_to_date('INSP_DATE')}))
            FROM MES.RUNSHEET
            WHERE INSP_DATE IS NOT NULL AND ORDER_DATE IS NOT NULL
            AND INSP_DATE != '' AND ORDER_DATE != ''
            AND {_to_date('INSP_DATE')} IS NOT NULL AND {_to_date('ORDER_DATE')} IS NOT NULL
        """)
        avg_leadtime = cursor.fetchone()[0] or 0
        
        conn.close()
        
        return JsonResponse({
            'status': 'success',
            'data': {
                'months': months_n,
                'today_works': recent_works,
                'works_change': round(works_change, 1),
                'total_works': total_works,
                'today_defects': recent_defects,
                'defects_change': round(defects_change, 1),
                'defect_rate': round(defect_rate, 2),
                'today_outsource': recent_outsource,
                'total_outsource': total_outsource,
                'outsource_change': round(outsource_change, 1),
                'completion_rate': round(completion_rate, 1),
                'avg_leadtime': round(avg_leadtime, 1)
            }
        })
    except Exception as e:
        error_detail = traceback.format_exc()
        print(f"[ERROR] daily-kpis: {error_detail}")
        return JsonResponse({'status': 'error', 'error': str(e), 'detail': error_detail}, status=500)


@csrf_exempt
def get_daily_works(request):
    """작업 목록 (기간 필터 반영)"""
    try:
        conn = _get_conn()
        cursor = conn.cursor()
        cursor.execute("SELECT TABLE_NAME FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_SCHEMA = 'MES' AND TABLE_NAME = 'RUNSHEET'")
        if not cursor.fetchone():
            conn.close()
            return JsonResponse({'status': 'error', 'error': 'RUNSHEET 없음'}, status=503)

        months = request.GET.get("months")
        try:
            months_n = int(months) if months else 6
        except Exception:
            months_n = 6
        days = months_n * 30
        
        runsheet_cols = _get_table_columns(cursor, "RUNSHEET")
        status_col = _pick_column(runsheet_cols, ["STATUS", "RUNSHEET_STATUS", "STATE"])
        status_sel = f'R."{status_col}"' if status_col else '0'
        cursor.execute(f"""
            SELECT R.BARCODE, C.CUST_NM, D.DEPT_NM, R.ORDER_DATE, R.REQ_DLV_DATE, {status_sel}
            FROM MES.RUNSHEET R
            LEFT JOIN MES.CUST C ON {_join_on_float('R.CUST_SEQ', 'C.CUST_SEQ')}
            LEFT JOIN MES.DEPT D ON {_join_on_float('R.PROD_DEPT_SEQ', 'D.DEPT_SEQ')}
            WHERE {_safe_date_where('R.ORDER_DATE')} AND {_to_date('R.ORDER_DATE')} >= (DATEADD(day, -?, CAST(GETDATE() AS DATE)))
            ORDER BY {_to_date('R.ORDER_DATE')} DESC
            OFFSET 0 ROWS FETCH NEXT 100 ROWS ONLY
        """, (days,))
        
        rows = cursor.fetchall()
        conn.close()
        
        data = [{
            'barcode': row[0] or '-',
            'customer': row[1] or '미지정',
            'department': row[2] or '미지정',
            'order_date': row[3] or '-',
            'delivery_date': row[4] or '-',
            'status': row[5] if row[5] is not None else 0
        } for row in rows]
        
        return JsonResponse({'status': 'success', 'data': data})
    except Exception as e:
        print(f"[ERROR] daily-works: {traceback.format_exc()}")
        return JsonResponse({'status': 'error', 'error': str(e)}, status=500)


@csrf_exempt
def get_work_stats(request):
    """작업 실적 통계"""
    try:
        conn = _get_conn()
        cursor = conn.cursor()

        months = request.GET.get("months")
        try:
            months_n = int(months) if months else 12
        except Exception:
            months_n = 12
        
        runsheet_cols = _get_table_columns(cursor, "RUNSHEET")
        order_col = _pick_column(runsheet_cols, ["ORDER_DATE"])
        if order_col:
            cursor.execute(
                f"SELECT COUNT(*) FROM MES.RUNSHEET WHERE {_safe_date_where(order_col)} AND {_to_date(order_col)} >= (DATEADD(day, -?, CAST(GETDATE() AS DATE)))",
                (months_n * 30,)
            )
            total_works = cursor.fetchone()[0]
        else:
            cursor.execute("SELECT COUNT(*) FROM MES.RUNSHEET")
            total_works = cursor.fetchone()[0]
        
        cursor.execute(f"""
            SELECT AVG(DATEDIFF(day, {_to_date('ORDER_DATE')}, {_to_date('INSP_DATE')}))
            FROM MES.RUNSHEET
            WHERE INSP_DATE IS NOT NULL AND ORDER_DATE IS NOT NULL
            AND INSP_DATE != '' AND ORDER_DATE != ''
            AND {_to_date('INSP_DATE')} IS NOT NULL AND {_to_date('ORDER_DATE')} IS NOT NULL
        """)
        avg_leadtime = cursor.fetchone()[0] or 0
        
        cursor.execute("SELECT COUNT(DISTINCT CUST_SEQ) FROM MES.RUNSHEET WHERE CUST_SEQ IS NOT NULL")
        active_customers = cursor.fetchone()[0]
        
        cursor.execute("SELECT COUNT(*) FROM MES.PRODUCT")
        total_products = cursor.fetchone()[0]
        
        cursor.execute(f"""
            SELECT FORMAT(CAST({_to_date('ORDER_DATE')} AS DATE), 'yyyy-MM') as ym, COUNT(*) as cnt
            FROM MES.RUNSHEET
            WHERE {_safe_date_where('ORDER_DATE')}
            AND {_to_date('ORDER_DATE')} >= (DATEADD(day, -?, CAST(GETDATE() AS DATE)))
            GROUP BY FORMAT(CAST({_to_date('ORDER_DATE')} AS DATE), 'yyyy-MM')
            ORDER BY ym ASC
        """, (months_n * 30,))
        rows = cursor.fetchall()
        monthly_trend = [{'month': row[0], 'count': row[1]} for row in rows[:months_n]]
        
        date_filter_sql = f" AND {_safe_date_where('R.ORDER_DATE')} AND {_to_date('R.ORDER_DATE')} >= (DATEADD(day, -(? * 30), CAST(GETDATE() AS DATE)))"

        cursor.execute(f"""
            SELECT D.DEPT_NM, COUNT(*) as cnt
            FROM MES.RUNSHEET R
            LEFT JOIN MES.DEPT D ON {_join_on_float('R.PROD_DEPT_SEQ', 'D.DEPT_SEQ')}
            WHERE D.DEPT_NM IS NOT NULL AND D.DEPT_NM != '' {date_filter_sql}
            GROUP BY D.DEPT_NM
            ORDER BY cnt DESC
            OFFSET 0 ROWS FETCH NEXT 10 ROWS ONLY
        """, (months_n,))
        dept_distribution = [{'name': row[0], 'count': row[1]} for row in cursor.fetchall()]

        cursor.execute(f"""
            SELECT C.CUST_NM, COUNT(*) as cnt
            FROM MES.RUNSHEET R
            LEFT JOIN MES.CUST C ON {_join_on_float('R.CUST_SEQ', 'C.CUST_SEQ')}
            WHERE C.CUST_NM IS NOT NULL AND C.CUST_NM != '' {date_filter_sql}
            GROUP BY C.CUST_NM
            ORDER BY cnt DESC
            OFFSET 0 ROWS FETCH NEXT 10 ROWS ONLY
        """, (months_n,))
        customer_distribution = [{'name': row[0], 'count': row[1]} for row in cursor.fetchall()]

        cursor.execute(f"""
            SELECT P.ITEM_NM, COUNT(*) as cnt
            FROM MES.RUNSHEET R
            LEFT JOIN MES.PRODUCT P ON {_join_on_float('R.ITEM_SEQ', 'P.ITEM_SEQ')}
            WHERE P.ITEM_NM IS NOT NULL AND P.ITEM_NM != '' {date_filter_sql}
            GROUP BY P.ITEM_NM
            ORDER BY cnt DESC
            OFFSET 0 ROWS FETCH NEXT 10 ROWS ONLY
        """, (months_n,))
        product_distribution = [{'name': row[0], 'count': row[1]} for row in cursor.fetchall()]
        
        conn.close()
        
        return JsonResponse({
            'status': 'success',
            'data': {
                'total_works': total_works,
                'avg_leadtime': round(avg_leadtime, 1),
                'active_customers': active_customers,
                'total_products': total_products,
                'monthly_trend': monthly_trend,
                'dept_distribution': dept_distribution,
                'customer_distribution': customer_distribution,
                'product_distribution': product_distribution,
            }
        })
    except Exception as e:
        print(f"[ERROR] work-stats: {traceback.format_exc()}")
        return JsonResponse({'status': 'error', 'error': str(e)}, status=500)


@csrf_exempt
def get_quality_stats(request):
    """품질 통계"""
    try:
        conn = _get_conn()
        cursor = conn.cursor()

        months = request.GET.get("months")
        try:
            months_n = int(months) if months else 12
        except Exception:
            months_n = 12

        badness_cols = _get_table_columns(cursor, "BADNESS")
        badness_date_col = _pick_column(badness_cols, ["INS_DATE", "BADNESS_DATE", "REG_DATE", "CREATED_AT"])
        
        if badness_date_col:
            cursor.execute(
                f"SELECT COUNT(*) FROM MES.BADNESS WHERE {_safe_date_where(badness_date_col)} AND {_to_date(badness_date_col)} >= (DATEADD(day, -?, CAST(GETDATE() AS DATE)))",
                (months_n * 30,)
            )
            total_defects = cursor.fetchone()[0]
        else:
            cursor.execute("SELECT COUNT(*) FROM MES.BADNESS")
            total_defects = cursor.fetchone()[0]
        
        runsheet_cols = _get_table_columns(cursor, "RUNSHEET")
        order_col = _pick_column(runsheet_cols, ["ORDER_DATE"])
        if badness_date_col and order_col:
            cursor.execute(
                f"SELECT COUNT(*) FROM MES.RUNSHEET R WHERE {_safe_date_where('R.' + order_col)} AND {_to_date('R.' + order_col)} >= (DATEADD(day, -?, CAST(GETDATE() AS DATE)))",
                (months_n * 30,)
            )
            period_results = cursor.fetchone()[0] or 0
            defect_rate = (total_defects / period_results * 100) if period_results > 0 else 0
        else:
            cursor.execute("SELECT COUNT(*) FROM MES.RUNSHEET_RESULT")
            total_results = cursor.fetchone()[0]
            defect_rate = (total_defects / total_results * 100) if total_results > 0 else 0
        
        if badness_date_col:
            cursor.execute(f"""
                SELECT BADNESS_TYPE, COUNT(*) as cnt
                FROM MES.BADNESS
                WHERE BADNESS_TYPE IS NOT NULL
                AND {_safe_date_where(badness_date_col)} AND {_to_date(badness_date_col)} >= (DATEADD(day, -?, CAST(GETDATE() AS DATE)))
                GROUP BY BADNESS_TYPE
                ORDER BY cnt DESC
                OFFSET 0 ROWS FETCH NEXT 5 ROWS ONLY
            """, (months_n * 30,))
        else:
            cursor.execute("""
                SELECT BADNESS_TYPE, COUNT(*) as cnt
                FROM MES.BADNESS
                WHERE BADNESS_TYPE IS NOT NULL
                GROUP BY BADNESS_TYPE
                ORDER BY cnt DESC
                OFFSET 0 ROWS FETCH NEXT 5 ROWS ONLY
            """)
        defect_types = [{'type': row[0] or '미분류', 'count': row[1]} for row in cursor.fetchall()]
        
        if badness_date_col:
            cursor.execute(f"""
                SELECT FORMAT(CAST({_to_date(badness_date_col)} AS DATE), 'yyyy-MM') as ym, COUNT(*) as cnt
                FROM MES.BADNESS
                WHERE {_safe_date_where(badness_date_col)} AND {_to_date(badness_date_col)} >= (DATEADD(day, -?, CAST(GETDATE() AS DATE)))
                GROUP BY FORMAT(CAST({_to_date(badness_date_col)} AS DATE), 'yyyy-MM')
                ORDER BY ym ASC
            """, (months_n * 30,))
        else:
            cursor.execute("SELECT '날짜컬럼없음' as ym, 0 as cnt")
        monthly_defects = [{'month': row[0], 'count': row[1]} for row in cursor.fetchall()]
        monthly_defects.reverse()
        
        conn.close()
        
        return JsonResponse({
            'status': 'success',
            'data': {
                'total_defects': total_defects,
                'defect_rate': round(defect_rate, 2),
                'defect_types': defect_types,
                'monthly_defects': monthly_defects
            }
        })
    except Exception as e:
        print(f"[ERROR] quality-stats: {traceback.format_exc()}")
        return JsonResponse({'status': 'error', 'error': str(e)}, status=500)


@csrf_exempt
def get_outsource_stats(request):
    """외주 통계"""
    try:
        conn = _get_conn()
        cursor = conn.cursor()
        cursor.execute("SELECT TABLE_NAME FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_SCHEMA = 'MES' AND TABLE_NAME IN ('OUTSOURCE','VENDOR')")
        tables = {row[0] for row in cursor.fetchall()}
        if 'OUTSOURCE' not in tables:
            conn.close()
            return JsonResponse({'status': 'error', 'error': 'OUTSOURCE 테이블 없음. datasets/ CSV를 load_db.py로 로드하세요.'}, status=503)

        months = request.GET.get("months")
        try:
            months_n = int(months) if months else 12
        except Exception:
            months_n = 12

        outsource_cols = _get_table_columns(cursor, "OUTSOURCE")
        amount_col = _pick_column(outsource_cols, ["AMT", "PRICE", "COST", "AMOUNT"])
        date_col = _pick_column(outsource_cols, ["INS_DATE", "REQ_DLV_DATE", "ORDER_DATE"])
        vendor_cols = _get_table_columns(cursor, "VENDOR")
        vendor_name_col = _pick_column(vendor_cols, ["VENDOR_NM", "VENDOR_NAME", "NAME"])
        
        cursor.execute("SELECT COUNT(*) FROM MES.OUTSOURCE")
        all_time_outsource = cursor.fetchone()[0]
        
        if amount_col:
            cursor.execute(f"SELECT SUM(CAST({amount_col} AS FLOAT)) FROM MES.OUTSOURCE WHERE {amount_col} IS NOT NULL AND LTRIM(RTRIM({amount_col})) != ''")
            all_time_amount = cursor.fetchone()[0] or 0
        else:
            all_time_amount = 0

        if date_col:
            cursor.execute(
                f"SELECT COUNT(*) FROM MES.OUTSOURCE WHERE {_safe_date_where(date_col)} AND {_to_date(date_col)} >= (DATEADD(day, -?, CAST(GETDATE() AS DATE)))",
                (months_n * 30,)
            )
            total_outsource = cursor.fetchone()[0] or 0
            if amount_col:
                cursor.execute(
                    f"SELECT SUM(CAST({amount_col} AS FLOAT)) FROM MES.OUTSOURCE WHERE {_safe_date_where(date_col)} AND {_to_date(date_col)} >= (DATEADD(day, -?, CAST(GETDATE() AS DATE))) AND {amount_col} IS NOT NULL AND LTRIM(RTRIM({amount_col})) != ''",
                    (months_n * 30,)
                )
                total_amount = cursor.fetchone()[0] or 0
            else:
                total_amount = 0
        else:
            total_outsource = all_time_outsource
            total_amount = all_time_amount
        
        if date_col:
            cursor.execute(
                f"SELECT COUNT(DISTINCT VENDOR_SEQ) FROM MES.OUTSOURCE WHERE VENDOR_SEQ IS NOT NULL AND {_safe_date_where(date_col)} AND {_to_date(date_col)} >= (DATEADD(day, -?, CAST(GETDATE() AS DATE)))",
                (months_n * 30,)
            )
        else:
            cursor.execute("SELECT COUNT(DISTINCT VENDOR_SEQ) FROM MES.OUTSOURCE WHERE VENDOR_SEQ IS NOT NULL")
        vendor_count = cursor.fetchone()[0] or 0
        
        if vendor_name_col:
            if date_col:
                date_col_o = f"O.{date_col}"
                cursor.execute(f"""
                    SELECT V.{vendor_name_col}, COUNT(*) as cnt
                    FROM MES.OUTSOURCE O
                    LEFT JOIN MES.VENDOR V ON {_join_on_float('O.VENDOR_SEQ', 'V.VENDOR_SEQ')}
                    WHERE V.{vendor_name_col} IS NOT NULL AND V.{vendor_name_col} != ''
                    AND {_safe_date_where(date_col_o)} AND {_to_date(date_col_o)} >= (DATEADD(day, -?, CAST(GETDATE() AS DATE)))
                    GROUP BY V.{vendor_name_col}
                    ORDER BY cnt DESC
                    OFFSET 0 ROWS FETCH NEXT 10 ROWS ONLY
                """, (months_n * 30,))
            else:
                cursor.execute(f"""
                    SELECT V.{vendor_name_col}, COUNT(*) as cnt
                    FROM MES.OUTSOURCE O
                    LEFT JOIN MES.VENDOR V ON {_join_on_float('O.VENDOR_SEQ', 'V.VENDOR_SEQ')}
                    WHERE V.{vendor_name_col} IS NOT NULL AND V.{vendor_name_col} != ''
                    GROUP BY V.{vendor_name_col}
                    ORDER BY cnt DESC
                    OFFSET 0 ROWS FETCH NEXT 10 ROWS ONLY
                """)
            vendor_distribution = [{'name': row[0], 'count': row[1]} for row in cursor.fetchall()]
        else:
            vendor_distribution = []
        
        if not vendor_distribution and (total_outsource or all_time_outsource):
            if date_col:
                date_col_o = f"O.{date_col}"
                cursor.execute(f"""
                    SELECT CAST(O.VENDOR_SEQ AS VARCHAR), COUNT(*) as cnt
                    FROM MES.OUTSOURCE O
                    WHERE O.VENDOR_SEQ IS NOT NULL AND LTRIM(RTRIM(cast(O.VENDOR_SEQ as varchar))) != ''
                    AND {_safe_date_where(date_col_o)} AND {_to_date(date_col_o)} >= (DATEADD(day, -?, CAST(GETDATE() AS DATE)))
                    GROUP BY O.VENDOR_SEQ
                    ORDER BY cnt DESC
                    OFFSET 0 ROWS FETCH NEXT 10 ROWS ONLY
                """, (months_n * 30,))
            else:
                cursor.execute("""
                    SELECT CAST(O.VENDOR_SEQ AS VARCHAR), COUNT(*) as cnt
                    FROM MES.OUTSOURCE O
                    WHERE O.VENDOR_SEQ IS NOT NULL AND LTRIM(RTRIM(cast(O.VENDOR_SEQ as varchar))) != ''
                    GROUP BY O.VENDOR_SEQ
                    ORDER BY cnt DESC
                    OFFSET 0 ROWS FETCH NEXT 10 ROWS ONLY
                """)
            vendor_distribution = [{'name': f"업체(SEQ: {row[0]})", 'count': row[1]} for row in cursor.fetchall()]
        if not vendor_distribution:
            vendor_distribution = [{'name': '외주 데이터 없음', 'count': 0}]
        
        if date_col:
            cursor.execute(f"""
                SELECT FORMAT(CAST({_to_date(date_col)} AS DATE), 'yyyy-MM') as ym, COUNT(*) as cnt
                FROM MES.OUTSOURCE
                WHERE {_safe_date_where(date_col)} AND {_to_date(date_col)} >= (DATEADD(day, -?, CAST(GETDATE() AS DATE)))
                GROUP BY FORMAT(CAST({_to_date(date_col)} AS DATE), 'yyyy-MM')
                ORDER BY ym ASC
            """, (months_n * 30,))
        else:
            cursor.execute("SELECT '날짜컬럼없음' as ym, 0 as cnt")
        monthly_trend = [{'month': row[0], 'count': row[1]} for row in cursor.fetchall()]
        monthly_trend.reverse()
        
        if not monthly_trend:
            monthly_trend = [{'month': '데이터 없음', 'count': 0}]
        
        conn.close()
        
        return JsonResponse({
            'status': 'success',
            'data': {
                'total_outsource': total_outsource,
                'total_amount': total_amount,
                'all_time_outsource': all_time_outsource,
                'all_time_amount': all_time_amount,
                'vendor_count': vendor_count,
                'vendor_distribution': vendor_distribution,
                'monthly_trend': monthly_trend
            }
        })
    except Exception as e:
        print(f"[ERROR] outsource-stats: {traceback.format_exc()}")
        return JsonResponse({'status': 'error', 'error': str(e)}, status=500)


@csrf_exempt
def get_customer_stats(request):
    """고객사 통계"""
    try:
        conn = _get_conn()
        cursor = conn.cursor()

        months = request.GET.get("months")
        try:
            months_n = int(months) if months else 12
        except Exception:
            months_n = 12

        runsheet_cols = _get_table_columns(cursor, "RUNSHEET")
        order_col = _pick_column(runsheet_cols, ["ORDER_DATE"])
        date_filter_sql = ""
        params: list[object] = []
        if order_col:
            date_filter_sql = f" AND {_safe_date_where('R.' + order_col)} AND {_to_date('R.' + order_col)} >= (DATEADD(day, -(? * 30), CAST(GETDATE() AS DATE)))"
            params.append(months_n)
        
        cursor.execute("SELECT COUNT(*) FROM MES.CUST")
        total_customers = cursor.fetchone()[0]

        cursor.execute(f"""
            SELECT COUNT(*)
            FROM MES.RUNSHEET R
            WHERE R.CUST_SEQ IS NOT NULL AND R.CUST_SEQ != '' {date_filter_sql}
        """, params)
        runsheet_rows_with_cust = cursor.fetchone()[0] or 0

        cursor.execute(f"""
            SELECT COUNT(*)
            FROM MES.RUNSHEET R
            LEFT JOIN MES.CUST C ON {_join_on_float('R.CUST_SEQ', 'C.CUST_SEQ')}
            WHERE C.CUST_NM IS NOT NULL AND C.CUST_NM != '' {date_filter_sql}
        """, params)
        runsheet_rows_with_cust_name = cursor.fetchone()[0] or 0

        cursor.execute(f"""
            SELECT COUNT(DISTINCT C.CUST_NM)
            FROM MES.RUNSHEET R
            LEFT JOIN MES.CUST C ON {_join_on_float('R.CUST_SEQ', 'C.CUST_SEQ')}
            WHERE C.CUST_NM IS NOT NULL AND C.CUST_NM != '' {date_filter_sql}
        """, params)
        active_customers = cursor.fetchone()[0] or 0
        
        cursor.execute(f"""
            SELECT C.CUST_NM, COUNT(*) as cnt
            FROM MES.RUNSHEET R
            LEFT JOIN MES.CUST C ON {_join_on_float('R.CUST_SEQ', 'C.CUST_SEQ')}
            WHERE C.CUST_NM IS NOT NULL AND C.CUST_NM != '' {date_filter_sql}
            GROUP BY C.CUST_NM
            ORDER BY cnt DESC
            OFFSET 0 ROWS FETCH NEXT 10 ROWS ONLY
        """, params)
        customer_ranking = [{'name': row[0], 'count': row[1]} for row in cursor.fetchall()]
        
        cursor.execute(f"""
            SELECT C.CUST_NM, COUNT(B.RUNSHEET_RESULT_SEQ) as defect_cnt
            FROM MES.RUNSHEET R
            LEFT JOIN MES.CUST C ON {_join_on_float('R.CUST_SEQ', 'C.CUST_SEQ')}
            LEFT JOIN MES.RUNSHEET_RESULT RR ON R.BARCODE = RR.BARCODE
            LEFT JOIN MES.BADNESS B ON RR.RUNSHEET_RESULT_SEQ = B.RUNSHEET_RESULT_SEQ
            WHERE C.CUST_NM IS NOT NULL AND C.CUST_NM != '' {date_filter_sql}
            GROUP BY C.CUST_NM
            ORDER BY defect_cnt DESC
            OFFSET 0 ROWS FETCH NEXT 10 ROWS ONLY
        """, params)
        customer_defects = [{'name': row[0], 'defects': row[1]} for row in cursor.fetchall()]
        
        if not customer_ranking:
            customer_ranking = [{'name': 'JOIN 데이터 없음', 'count': 0}]
        if not customer_defects:
            customer_defects = [{'name': 'JOIN 데이터 없음', 'defects': 0}]
        
        conn.close()
        
        return JsonResponse({
            'status': 'success',
            'data': {
                'total_customers': total_customers,
                'active_customers': active_customers,
                'join_health': {
                    'runsheet_rows_with_cust_seq': runsheet_rows_with_cust,
                    'runsheet_rows_with_cust_name': runsheet_rows_with_cust_name,
                },
                'customer_ranking': customer_ranking,
                'customer_defects': customer_defects
            }
        })
    except Exception as e:
        print(f"[ERROR] customer-stats: {traceback.format_exc()}")
        return JsonResponse({'status': 'error', 'error': str(e)}, status=500)


@csrf_exempt
def get_product_stats(request):
    """품목 통계"""
    try:
        conn = _get_conn()
        cursor = conn.cursor()

        months = request.GET.get("months")
        try:
            months_n = int(months) if months else 12
        except Exception:
            months_n = 12

        runsheet_cols = _get_table_columns(cursor, "RUNSHEET")
        order_col = _pick_column(runsheet_cols, ["ORDER_DATE"])
        date_filter_sql = ""
        params: list[object] = []
        if order_col:
            date_filter_sql = f" AND {_safe_date_where('R.' + order_col)} AND {_to_date('R.' + order_col)} >= (DATEADD(day, -(? * 30), CAST(GETDATE() AS DATE)))"
            params.append(months_n)
        
        cursor.execute("SELECT COUNT(*) FROM MES.PRODUCT")
        total_products = cursor.fetchone()[0]
        
        cursor.execute(f"""
            SELECT P.ITEM_NM, COUNT(*) as cnt
            FROM MES.RUNSHEET R
            LEFT JOIN MES.PRODUCT P ON {_join_on_float('R.ITEM_SEQ', 'P.ITEM_SEQ')}
            WHERE P.ITEM_NM IS NOT NULL AND P.ITEM_NM != '' {date_filter_sql}
            GROUP BY P.ITEM_NM
            ORDER BY cnt DESC
            OFFSET 0 ROWS FETCH NEXT 10 ROWS ONLY
        """, params)
        product_ranking = [{'name': row[0], 'count': row[1]} for row in cursor.fetchall()]
        
        cursor.execute("""
            SELECT ITEM_TYPE, COUNT(*) as cnt
            FROM MES.PRODUCT
            WHERE ITEM_TYPE IS NOT NULL
            GROUP BY ITEM_TYPE
            ORDER BY cnt DESC
            OFFSET 0 ROWS FETCH NEXT 5 ROWS ONLY
        """)
        type_distribution = [{'type': row[0], 'count': row[1]} for row in cursor.fetchall()]
        
        conn.close()
        
        return JsonResponse({
            'status': 'success',
            'data': {
                'total_products': total_products,
                'product_ranking': product_ranking,
                'type_distribution': type_distribution
            }
        })
    except Exception as e:
        print(f"[ERROR] product-stats: {traceback.format_exc()}")
        return JsonResponse({'status': 'error', 'error': str(e)}, status=500)


@csrf_exempt
def get_department_stats(request):
    """부서 통계"""
    try:
        conn = _get_conn()
        cursor = conn.cursor()

        months = request.GET.get("months")
        try:
            months_n = int(months) if months else 12
        except Exception:
            months_n = 12

        runsheet_cols = _get_table_columns(cursor, "RUNSHEET")
        order_col = _pick_column(runsheet_cols, ["ORDER_DATE"])
        date_filter_sql = ""
        params: list[object] = []
        if order_col:
            date_filter_sql = f" AND {_safe_date_where('R.' + order_col)} AND {_to_date('R.' + order_col)} >= (DATEADD(day, -(? * 30), CAST(GETDATE() AS DATE)))"
            params.append(months_n)
        
        cursor.execute("SELECT COUNT(*) FROM MES.DEPT")
        total_departments = cursor.fetchone()[0]
        
        cursor.execute("SELECT COUNT(*) FROM MES.RUNSHEET R WHERE R.PROD_DEPT_SEQ IS NOT NULL AND LTRIM(RTRIM(R.PROD_DEPT_SEQ)) != ''")
        runsheet_rows_with_dept_seq = cursor.fetchone()[0] or 0
        cursor.execute(f"""
            SELECT COUNT(*)
            FROM MES.RUNSHEET R
            LEFT JOIN MES.DEPT D ON {_join_on_float('R.PROD_DEPT_SEQ', 'D.DEPT_SEQ')}
            WHERE D.DEPT_NM IS NOT NULL AND D.DEPT_NM != '' {date_filter_sql}
        """, params)
        runsheet_rows_with_dept_name = cursor.fetchone()[0] or 0

        cursor.execute(f"""
            SELECT D.DEPT_NM, COUNT(*) as cnt
            FROM MES.RUNSHEET R
            LEFT JOIN MES.DEPT D ON {_join_on_float('R.PROD_DEPT_SEQ', 'D.DEPT_SEQ')}
            WHERE D.DEPT_NM IS NOT NULL AND D.DEPT_NM != '' {date_filter_sql}
            GROUP BY D.DEPT_NM
            ORDER BY cnt DESC
        """, params)
        dept_workload = [{'name': row[0], 'count': row[1]} for row in cursor.fetchall()]
        
        cursor.execute(f"""
            SELECT D.DEPT_NM, AVG(DATEDIFF(day, {_to_date('R.ORDER_DATE')}, {_to_date('R.INSP_DATE')})) as avg_time
            FROM MES.RUNSHEET R
            LEFT JOIN MES.DEPT D ON {_join_on_float('R.PROD_DEPT_SEQ', 'D.DEPT_SEQ')}
            WHERE D.DEPT_NM IS NOT NULL 
            AND D.DEPT_NM != ''
            AND R.INSP_DATE IS NOT NULL 
            AND R.ORDER_DATE IS NOT NULL
            AND R.INSP_DATE != '' 
            AND R.ORDER_DATE != ''
            AND {_safe_date_where('R.INSP_DATE')} AND {_safe_date_where('R.ORDER_DATE')}
            {date_filter_sql}
            GROUP BY D.DEPT_NM
            ORDER BY avg_time
        """, params)
        dept_efficiency = [{'name': row[0], 'avg_days': round(row[1], 1) if row[1] else 0} for row in cursor.fetchall()]
        
        if not dept_workload:
            dept_workload = [{'name': '연결된 부서 데이터 없음', 'count': 0}]
        if not dept_efficiency:
            dept_efficiency = [{'name': '처리시간 데이터 없음', 'avg_days': 0}]
        
        conn.close()
        
        return JsonResponse({
            'status': 'success',
            'data': {
                'total_departments': total_departments,
                'join_health': {
                    'runsheet_rows_with_dept_seq': runsheet_rows_with_dept_seq,
                    'runsheet_rows_with_dept_name': runsheet_rows_with_dept_name,
                },
                'dept_workload': dept_workload,
                'dept_efficiency': dept_efficiency
            }
        })
    except Exception as e:
        print(f"[ERROR] department-stats: {traceback.format_exc()}")
        return JsonResponse({'status': 'error', 'error': str(e)}, status=500)


@csrf_exempt
def get_delivery_stats(request):
    """납기 통계"""
    try:
        conn = _get_conn()
        cursor = conn.cursor()

        months = request.GET.get("months")
        try:
            months_n = int(months) if months else 12
        except Exception:
            months_n = 12

        runsheet_cols = _get_table_columns(cursor, "RUNSHEET")
        order_col = _pick_column(runsheet_cols, ["ORDER_DATE"])
        date_filter_sql = ""
        params: list[object] = []
        if order_col:
            date_filter_sql = f" AND {_safe_date_where(order_col)} AND {_to_date(order_col)} >= (DATEADD(day, -(? * 30), CAST(GETDATE() AS DATE)))"
            params.append(months_n)
        
        cursor.execute(
            f"""
            SELECT 
                COUNT(*) as total,
                SUM(CASE WHEN {_to_date('INSP_DATE')} <= {_to_date('REQ_DLV_DATE')} THEN 1 ELSE 0 END) as on_time
            FROM MES.RUNSHEET
            WHERE INSP_DATE IS NOT NULL 
            AND REQ_DLV_DATE IS NOT NULL
            AND INSP_DATE != '' 
            AND REQ_DLV_DATE != ''
            AND {_safe_date_where('INSP_DATE')} AND {_safe_date_where('REQ_DLV_DATE')}
            {date_filter_sql}
        """,
            params if date_filter_sql else (),
        )
        result = cursor.fetchone()
        total = result[0] or 0
        on_time = result[1] or 0
        on_time_rate = (on_time / total * 100) if total > 0 else 0
        
        cursor.execute(
            f"""
            SELECT AVG(DATEDIFF(day, {_to_date('REQ_DLV_DATE')}, {_to_date('INSP_DATE')}))
            FROM MES.RUNSHEET
            WHERE INSP_DATE IS NOT NULL 
            AND REQ_DLV_DATE IS NOT NULL
            AND INSP_DATE != '' 
            AND REQ_DLV_DATE != ''
            AND {_to_date('INSP_DATE')} > {_to_date('REQ_DLV_DATE')}
            {date_filter_sql}
        """,
            params if date_filter_sql else (),
        )
        avg_delay = cursor.fetchone()[0] or 0
        
        date_filter_r = f" AND {_safe_date_where('R.' + order_col)} AND {_to_date('R.' + order_col)} >= (DATEADD(day, -(? * 30), CAST(GETDATE() AS DATE)))" if order_col else ""
        cursor.execute(f"""
            SELECT 
                C.CUST_NM,
                COUNT(*) as total,
                SUM(CASE WHEN {_to_date('R.INSP_DATE')} <= {_to_date('R.REQ_DLV_DATE')} THEN 1 ELSE 0 END) as on_time
            FROM MES.RUNSHEET R
            LEFT JOIN MES.CUST C ON {_join_on_float('R.CUST_SEQ', 'C.CUST_SEQ')}
            WHERE R.INSP_DATE IS NOT NULL AND R.REQ_DLV_DATE IS NOT NULL AND C.CUST_NM IS NOT NULL
            AND R.INSP_DATE != '' AND R.REQ_DLV_DATE != ''
            AND {_safe_date_where('R.INSP_DATE')} AND {_safe_date_where('R.REQ_DLV_DATE')}
            {date_filter_r}
            GROUP BY C.CUST_NM
            HAVING COUNT(*) >= 5
            ORDER BY on_time DESC
            OFFSET 0 ROWS FETCH NEXT 10 ROWS ONLY
        """,
            params if date_filter_r else (),
        )
        customer_delivery = [{'name': row[0], 'rate': round(row[2]/row[1]*100, 1)} for row in cursor.fetchall()]
        
        conn.close()
        
        return JsonResponse({
            'status': 'success',
            'data': {
                'on_time_rate': round(on_time_rate, 1),
                'avg_delay': round(avg_delay, 1),
                'total_orders': total,
                'customer_delivery': customer_delivery
            }
        })
    except Exception as e:
        print(f"[ERROR] delivery-stats: {traceback.format_exc()}")
        return JsonResponse({'status': 'error', 'error': str(e)}, status=500)


@csrf_exempt
def get_ocap_stats(request):
    """OCAP 건수·상태별 (VIEW_OCAP), 기간 필터"""
    try:
        conn = _get_conn()
        cursor = conn.cursor()
        if not _table_exists(cursor, "VIEW_OCAP"):
            conn.close()
            return JsonResponse({'status': 'success', 'data': {'total': 0, 'by_status': [], 'by_type': [], 'monthly': [], 'table_rows': []}})
        months = request.GET.get("months", "12")
        try:
            months_n = max(1, int(months))
        except Exception:
            months_n = 12
        days = months_n * 30
        date_col = "ISSUE_DATE"
        dc = _safe_date_expr(date_col, use_try_cast=True)
        where = f"AND {date_col} IS NOT NULL AND LTRIM(RTRIM({date_col})) != '' AND {dc} IS NOT NULL AND {dc} >= (DATEADD(day, -{days}, CAST(GETDATE() AS DATE)))"
        cursor.execute(f"SELECT COUNT(*) FROM MES.VIEW_OCAP WHERE 1=1 {where}")
        total = cursor.fetchone()[0] or 0
        cursor.execute(f"""
            SELECT OC_STATUS_NM, COUNT(*) as cnt FROM MES.VIEW_OCAP
            WHERE OC_STATUS_NM IS NOT NULL AND LTRIM(RTRIM(OC_STATUS_NM)) != '' {where}
            GROUP BY OC_STATUS_NM ORDER BY cnt DESC OFFSET 0 ROWS FETCH NEXT 10 ROWS ONLY
        """)
        by_status = [{'name': row[0], 'count': row[1]} for row in cursor.fetchall()]
        cursor.execute(f"""
            SELECT OC_TYPE_NM, COUNT(*) as cnt FROM MES.VIEW_OCAP
            WHERE OC_TYPE_NM IS NOT NULL AND LTRIM(RTRIM(OC_TYPE_NM)) != '' {where}
            GROUP BY OC_TYPE_NM ORDER BY cnt DESC OFFSET 0 ROWS FETCH NEXT 10 ROWS ONLY
        """)
        by_type = [{'name': row[0], 'count': row[1]} for row in cursor.fetchall()]
        cursor.execute(f"""
            SELECT FORMAT(CAST({dc} AS DATE), 'yyyy-MM') as ym, COUNT(*) as cnt FROM MES.VIEW_OCAP WHERE 1=1 {where}
            GROUP BY FORMAT(CAST({dc} AS DATE), 'yyyy-MM') ORDER BY ym ASC
        """)
        monthly = [{'month': row[0], 'count': row[1]} for row in cursor.fetchall()]
        cursor.execute(f"""
            SELECT BARCODE, OC_TYPE_NM, OC_STATUS_NM, ISSUE_DATE, ISSUE_USER FROM MES.VIEW_OCAP WHERE 1=1 {where}
            ORDER BY ISSUE_DATE DESC OFFSET 0 ROWS FETCH NEXT 5 ROWS ONLY
        """)
        table_rows = [{'barcode': r[0], 'type': r[1], 'status': r[2], 'issue_date': r[3], 'user': r[4]} for r in cursor.fetchall()]
        conn.close()
        return JsonResponse({'status': 'success', 'data': {'total': total, 'by_status': by_status, 'by_type': by_type, 'monthly': monthly, 'table_rows': table_rows}})
    except Exception as e:
        print(f"[ERROR] ocap-stats: {traceback.format_exc()}")
        return JsonResponse({'status': 'error', 'error': str(e)}, status=500)


@csrf_exempt
def get_specout_stats(request):
    """규격이탈 건수·결과별 (VIEW_SPECOUT), 기간 필터"""
    try:
        conn = _get_conn()
        cursor = conn.cursor()
        if not _table_exists(cursor, "VIEW_SPECOUT"):
            conn.close()
            return JsonResponse({'status': 'success', 'data': {'total': 0, 'by_result': [], 'monthly': [], 'table_rows': []}})
        months = request.GET.get("months", "12")
        try:
            months_n = max(1, int(months))
        except Exception:
            months_n = 12
        days = months_n * 30
        date_col = "ISSUE_DATE"
        dc = _safe_date_expr(date_col, use_try_cast=True)
        where = f"AND {date_col} IS NOT NULL AND LTRIM(RTRIM({date_col})) != '' AND {dc} IS NOT NULL AND {dc} >= (DATEADD(day, -{days}, CAST(GETDATE() AS DATE)))"
        cursor.execute(f"SELECT COUNT(*) FROM MES.VIEW_SPECOUT WHERE 1=1 {where}")
        total = cursor.fetchone()[0] or 0
        cursor.execute(f"""
            SELECT EX_RESULT_NM, COUNT(*) as cnt FROM MES.VIEW_SPECOUT
            WHERE EX_RESULT_NM IS NOT NULL AND LTRIM(RTRIM(EX_RESULT_NM)) != '' {where}
            GROUP BY EX_RESULT_NM ORDER BY cnt DESC OFFSET 0 ROWS FETCH NEXT 10 ROWS ONLY
        """)
        by_result = [{'name': row[0], 'count': row[1]} for row in cursor.fetchall()]
        cursor.execute(f"""
            SELECT FORMAT(CAST({dc} AS DATE), 'yyyy-MM') as ym, COUNT(*) as cnt FROM MES.VIEW_SPECOUT WHERE 1=1 {where}
            GROUP BY FORMAT(CAST({dc} AS DATE), 'yyyy-MM') ORDER BY ym ASC
        """)
        monthly = [{'month': row[0], 'count': row[1]} for row in cursor.fetchall()]
        cursor.execute(f"""
            SELECT BARCODE, ISSUE_DATE, MEASURE_ITEM_NM, EX_RESULT_NM FROM MES.VIEW_SPECOUT WHERE 1=1 {where}
            ORDER BY ISSUE_DATE DESC OFFSET 0 ROWS FETCH NEXT 5 ROWS ONLY
        """)
        table_rows = [{'barcode': r[0], 'issue_date': r[1], 'measure_item': r[2], 'result': r[3]} for r in cursor.fetchall()]
        conn.close()
        return JsonResponse({'status': 'success', 'data': {'total': total, 'by_result': by_result, 'monthly': monthly, 'table_rows': table_rows}})
    except Exception as e:
        print(f"[ERROR] specout-stats: {traceback.format_exc()}")
        return JsonResponse({'status': 'error', 'error': str(e)}, status=500)


@csrf_exempt
def get_except_nc_stats(request):
    """부적합(NC) 건수·유형별 (VIEW_EXCEPT_NC), 기간 필터"""
    try:
        conn = _get_conn()
        cursor = conn.cursor()
        if not _table_exists(cursor, "VIEW_EXCEPT_NC"):
            conn.close()
            return JsonResponse({'status': 'success', 'data': {'total': 0, 'by_type': [], 'by_status': [], 'monthly': [], 'table_rows': []}})
        months = request.GET.get("months", "12")
        try:
            months_n = max(1, int(months))
        except Exception:
            months_n = 12
        days = months_n * 30
        date_col = "ISSUE_DATE"
        dc = _safe_date_expr(date_col, use_try_cast=True)
        where = f"AND {date_col} IS NOT NULL AND LTRIM(RTRIM({date_col})) != '' AND {dc} IS NOT NULL AND {dc} >= (DATEADD(day, -{days}, CAST(GETDATE() AS DATE)))"
        cursor.execute(f"SELECT COUNT(*) FROM MES.VIEW_EXCEPT_NC WHERE 1=1 {where}")
        total = cursor.fetchone()[0] or 0
        cursor.execute(f"""
            SELECT EX_TYPE_NM, COUNT(*) as cnt FROM MES.VIEW_EXCEPT_NC WHERE EX_TYPE_NM IS NOT NULL {where}
            GROUP BY EX_TYPE_NM ORDER BY cnt DESC OFFSET 0 ROWS FETCH NEXT 10 ROWS ONLY
        """)
        by_type = [{'name': row[0], 'count': row[1]} for row in cursor.fetchall()]
        cursor.execute(f"""
            SELECT EX_STATUS_NM, COUNT(*) as cnt FROM MES.VIEW_EXCEPT_NC WHERE EX_STATUS_NM IS NOT NULL {where}
            GROUP BY EX_STATUS_NM ORDER BY cnt DESC OFFSET 0 ROWS FETCH NEXT 10 ROWS ONLY
        """)
        by_status = [{'name': row[0], 'count': row[1]} for row in cursor.fetchall()]
        cursor.execute(f"""
            SELECT FORMAT(CAST({dc} AS DATE), 'yyyy-MM') as ym, COUNT(*) as cnt FROM MES.VIEW_EXCEPT_NC WHERE 1=1 {where}
            GROUP BY FORMAT(CAST({dc} AS DATE), 'yyyy-MM') ORDER BY ym ASC
        """)
        monthly = [{'month': row[0], 'count': row[1]} for row in cursor.fetchall()]
        cursor.execute(f"""
            SELECT BARCODE, EX_NO, EX_TYPE_NM, EX_STATUS_NM, ISSUE_DATE FROM MES.VIEW_EXCEPT_NC WHERE 1=1 {where}
            ORDER BY ISSUE_DATE DESC OFFSET 0 ROWS FETCH NEXT 5 ROWS ONLY
        """)
        table_rows = [{'barcode': r[0], 'ex_no': r[1], 'type': r[2], 'status': r[3], 'issue_date': r[4]} for r in cursor.fetchall()]
        conn.close()
        return JsonResponse({'status': 'success', 'data': {'total': total, 'by_type': by_type, 'by_status': by_status, 'monthly': monthly, 'table_rows': table_rows}})
    except Exception as e:
        print(f"[ERROR] except-nc-stats: {traceback.format_exc()}")
        return JsonResponse({'status': 'error', 'error': str(e)}, status=500)


@csrf_exempt
def get_except_ir_stats(request):
    """예외처리(IR) 건수 (VIEW_EXCEPT_IR), 기간 필터"""
    try:
        conn = _get_conn()
        cursor = conn.cursor()
        if not _table_exists(cursor, "VIEW_EXCEPT_IR"):
            conn.close()
            return JsonResponse({'status': 'success', 'data': {'total': 0, 'by_status': [], 'monthly': [], 'table_rows': []}})
        months = request.GET.get("months", "12")
        try:
            months_n = max(1, int(months))
        except Exception:
            months_n = 12
        days = months_n * 30
        date_col = "ISSUE_DATE"
        dc = _safe_date_expr(date_col, use_try_cast=True)
        where = f"AND {date_col} IS NOT NULL AND LTRIM(RTRIM({date_col})) != '' AND {dc} IS NOT NULL AND {dc} >= (DATEADD(day, -{days}, CAST(GETDATE() AS DATE)))"
        cursor.execute(f"SELECT COUNT(*) FROM MES.VIEW_EXCEPT_IR WHERE 1=1 {where}")
        total = cursor.fetchone()[0] or 0
        cursor.execute(f"""
            SELECT EX_STATUS_NM, COUNT(*) as cnt FROM MES.VIEW_EXCEPT_IR WHERE EX_STATUS_NM IS NOT NULL {where}
            GROUP BY EX_STATUS_NM ORDER BY cnt DESC OFFSET 0 ROWS FETCH NEXT 10 ROWS ONLY
        """)
        by_status = [{'name': row[0], 'count': row[1]} for row in cursor.fetchall()]
        cursor.execute(f"""
            SELECT FORMAT(CAST({dc} AS DATE), 'yyyy-MM') as ym, COUNT(*) as cnt FROM MES.VIEW_EXCEPT_IR WHERE 1=1 {where}
            GROUP BY FORMAT(CAST({dc} AS DATE), 'yyyy-MM') ORDER BY ym ASC
        """)
        monthly = [{'month': row[0], 'count': row[1]} for row in cursor.fetchall()]
        cursor.execute(f"""
            SELECT BARCODE, EX_NO, EX_TYPE_NM, EX_STATUS_NM, ISSUE_DATE FROM MES.VIEW_EXCEPT_IR WHERE 1=1 {where}
            ORDER BY ISSUE_DATE DESC OFFSET 0 ROWS FETCH NEXT 5 ROWS ONLY
        """)
        table_rows = [{'barcode': r[0], 'ex_no': r[1], 'type': r[2], 'status': r[3], 'issue_date': r[4]} for r in cursor.fetchall()]
        conn.close()
        return JsonResponse({'status': 'success', 'data': {'total': total, 'by_status': by_status, 'monthly': monthly, 'table_rows': table_rows}})
    except Exception as e:
        print(f"[ERROR] except-ir-stats: {traceback.format_exc()}")
        return JsonResponse({'status': 'error', 'error': str(e)}, status=500)


@csrf_exempt
def get_voc_stats(request):
    """VOC 건수·등급별·거래처별 (VIEW_VC_LIST), 기간 필터"""
    try:
        conn = _get_conn()
        cursor = conn.cursor()
        if not _table_exists(cursor, "VIEW_VC_LIST"):
            conn.close()
            return JsonResponse({'status': 'success', 'data': {'total': 0, 'by_grade': [], 'by_cust': [], 'monthly': [], 'table_rows': []}})
        months = request.GET.get("months", "12")
        try:
            months_n = max(1, int(months))
        except Exception:
            months_n = 12
        days = months_n * 30
        date_col = "REG_DATE"
        dc = _safe_date_expr(date_col, use_try_cast=True)
        where = f"AND {date_col} IS NOT NULL AND LTRIM(RTRIM({date_col})) != '' AND {dc} IS NOT NULL AND {dc} >= (DATEADD(day, -{days}, CAST(GETDATE() AS DATE)))"
        cursor.execute(f"SELECT COUNT(*) FROM KIS.VIEW_VC_LIST WHERE 1=1 {where}")
        total = cursor.fetchone()[0] or 0
        cursor.execute(f"""
            SELECT VOC_GRADE_NM, COUNT(*) as cnt FROM KIS.VIEW_VC_LIST
            WHERE VOC_GRADE_NM IS NOT NULL AND LTRIM(RTRIM(VOC_GRADE_NM)) != '' AND LEN(LTRIM(RTRIM(VOC_GRADE_NM))) < 20 {where}
            GROUP BY VOC_GRADE_NM ORDER BY cnt DESC OFFSET 0 ROWS FETCH NEXT 10 ROWS ONLY
        """)
        by_grade = [{'name': row[0], 'count': row[1]} for row in cursor.fetchall()]
        cursor.execute(f"""
            SELECT CUST_NM, COUNT(*) as cnt FROM KIS.VIEW_VC_LIST
            WHERE CUST_NM IS NOT NULL AND LTRIM(RTRIM(CUST_NM)) != '' {where}
            GROUP BY CUST_NM ORDER BY cnt DESC OFFSET 0 ROWS FETCH NEXT 10 ROWS ONLY
        """)
        by_cust = [{'name': row[0], 'count': row[1]} for row in cursor.fetchall()]
        cursor.execute(f"""
            SELECT FORMAT(CAST({dc} AS DATE), 'yyyy-MM') as ym, COUNT(*) as cnt FROM KIS.VIEW_VC_LIST WHERE 1=1 {where}
            GROUP BY FORMAT(CAST({dc} AS DATE), 'yyyy-MM') ORDER BY ym ASC
        """)
        monthly = [{'month': row[0], 'count': row[1]} for row in cursor.fetchall()]
        cursor.execute(f"""
            SELECT DOC_NO, CUST_NM, VOC_GRADE_NM, VOC_STATUS_NM, REG_DATE FROM KIS.VIEW_VC_LIST WHERE 1=1 {where}
            ORDER BY REG_DATE DESC OFFSET 0 ROWS FETCH NEXT 5 ROWS ONLY
        """)
        table_rows = [{'doc_no': r[0], 'cust': r[1], 'grade': r[2], 'status': r[3], 'reg_date': r[4]} for r in cursor.fetchall()]
        conn.close()
        return JsonResponse({'status': 'success', 'data': {'total': total, 'by_grade': by_grade, 'by_cust': by_cust, 'monthly': monthly, 'table_rows': table_rows}})
    except Exception as e:
        print(f"[ERROR] voc-stats: {traceback.format_exc()}")
        return JsonResponse({'status': 'error', 'error': str(e)}, status=500)


@csrf_exempt
def get_npo_stats(request):
    """NPO 건수·상태별·고객별 (VIEW_NPO_LIST), 기간 필터"""
    try:
        conn = _get_conn()
        cursor = conn.cursor()
        if not _table_exists(cursor, "VIEW_NPO_LIST"):
            conn.close()
            return JsonResponse({'status': 'success', 'data': {'total': 0, 'by_status': [], 'by_customer': [], 'monthly': [], 'table_rows': []}})
        months = request.GET.get("months", "12")
        try:
            months_n = max(1, int(months))
        except Exception:
            months_n = 12
        days = months_n * 30
        date_col = "CUST_REQ_DATE"
        dc = _safe_date_expr(date_col, use_try_cast=True)
        where = f"AND {date_col} IS NOT NULL AND LTRIM(RTRIM({date_col})) != '' AND {dc} IS NOT NULL AND {dc} >= (DATEADD(day, -{days}, CAST(GETDATE() AS DATE)))"
        cursor.execute(f"SELECT COUNT(*) FROM KIS.VIEW_NPO_LIST WHERE 1=1 {where}")
        total = cursor.fetchone()[0] or 0
        cursor.execute(f"""
            SELECT STATUS, COUNT(*) as cnt FROM KIS.VIEW_NPO_LIST WHERE STATUS IS NOT NULL {where}
            GROUP BY STATUS ORDER BY cnt DESC OFFSET 0 ROWS FETCH NEXT 10 ROWS ONLY
        """)
        by_status = [{'name': row[0], 'count': row[1]} for row in cursor.fetchall()]
        cursor.execute(f"""
            SELECT CUSTOMER, COUNT(*) as cnt FROM KIS.VIEW_NPO_LIST WHERE CUSTOMER IS NOT NULL AND LTRIM(RTRIM(CUSTOMER)) != '' {where}
            GROUP BY CUSTOMER ORDER BY cnt DESC OFFSET 0 ROWS FETCH NEXT 10 ROWS ONLY
        """)
        by_customer = [{'name': row[0], 'count': row[1]} for row in cursor.fetchall()]
        cursor.execute(f"""
            SELECT FORMAT(CAST({dc} AS DATE), 'yyyy-MM') as ym, COUNT(*) as cnt FROM KIS.VIEW_NPO_LIST WHERE 1=1 {where}
            GROUP BY FORMAT(CAST({dc} AS DATE), 'yyyy-MM') ORDER BY ym ASC
        """)
        monthly = [{'month': row[0], 'count': row[1]} for row in cursor.fetchall()]
        cursor.execute(f"""
            SELECT NPO_SEQ, STATUS, NPO_TYPE, TITLE, CUSTOMER, CUST_REQ_DATE FROM KIS.VIEW_NPO_LIST WHERE 1=1 {where}
            ORDER BY CUST_REQ_DATE DESC OFFSET 0 ROWS FETCH NEXT 5 ROWS ONLY
        """)
        table_rows = [{'npo_seq': r[0], 'status': r[1], 'npo_type': r[2], 'title': r[3], 'customer': r[4], 'req_date': r[5]} for r in cursor.fetchall()]
        conn.close()
        return JsonResponse({'status': 'success', 'data': {'total': total, 'by_status': by_status, 'by_customer': by_customer, 'monthly': monthly, 'table_rows': table_rows}})
    except Exception as e:
        print(f"[ERROR] npo-stats: {traceback.format_exc()}")
        return JsonResponse({'status': 'error', 'error': str(e)}, status=500)


@csrf_exempt
def get_sop_stats(request):
    """SOP 건수·부서별 (VIEW_SOP_LIST), 기간 필터(개정일)"""
    try:
        conn = _get_conn()
        cursor = conn.cursor()
        if not _table_exists(cursor, "VIEW_SOP_LIST"):
            conn.close()
            return JsonResponse({'status': 'success', 'data': {'total': 0, 'by_dept': [], 'monthly_rev': [], 'table_rows': []}})
        months = request.GET.get("months", "12")
        try:
            months_n = max(1, int(months))
        except Exception:
            months_n = 12
        days = months_n * 30
        cursor.execute("SELECT COUNT(DISTINCT CURRENT_SOP_SEQ) FROM MES.VIEW_SOP_LIST")
        total = cursor.fetchone()[0] or 0
        cursor.execute("""
            SELECT DEPT_NM, COUNT(DISTINCT CURRENT_SOP_SEQ) as cnt FROM MES.VIEW_SOP_LIST
            WHERE DEPT_NM IS NOT NULL AND LTRIM(RTRIM(DEPT_NM)) != ''
            GROUP BY DEPT_NM ORDER BY cnt DESC OFFSET 0 ROWS FETCH NEXT 15 ROWS ONLY
        """)
        by_dept = [{'name': row[0], 'count': row[1]} for row in cursor.fetchall()]
        date_col = "REV_DATE"
        dc = _safe_date_expr(date_col, use_try_cast=True)
        where = f"AND {date_col} IS NOT NULL AND LTRIM(RTRIM({date_col})) != '' AND {dc} IS NOT NULL AND {dc} >= (DATEADD(day, -{days}, CAST(GETDATE() AS DATE)))"
        cursor.execute(f"""
            SELECT FORMAT(CAST({dc} AS DATE), 'yyyy-MM') as ym, COUNT(*) as cnt FROM MES.VIEW_SOP_LIST WHERE 1=1 {where}
            GROUP BY FORMAT(CAST({dc} AS DATE), 'yyyy-MM') ORDER BY ym ASC
        """)
        monthly_rev = [{'month': row[0], 'count': row[1]} for row in cursor.fetchall()]
        cursor.execute(f"""
            SELECT SOP_DOC_NO, DEPT_NM, CUST_NM, ITEM_NM, REV_NO, REV_DATE FROM MES.VIEW_SOP_LIST WHERE 1=1 {where}
            ORDER BY REV_DATE DESC OFFSET 0 ROWS FETCH NEXT 5 ROWS ONLY
        """)
        table_rows = [{'doc_no': r[0], 'dept': r[1], 'cust': r[2], 'item': r[3], 'rev_no': r[4], 'rev_date': r[5]} for r in cursor.fetchall()]
        conn.close()
        return JsonResponse({'status': 'success', 'data': {'total': total, 'by_dept': by_dept, 'monthly_rev': monthly_rev, 'table_rows': table_rows}})
    except Exception as e:
        print(f"[ERROR] sop-stats: {traceback.format_exc()}")
        return JsonResponse({'status': 'error', 'error': str(e)}, status=500)


@csrf_exempt
def get_po_stats(request):
    """발주 건수·금액·월별 (VIEW_PO), 기간 필터"""
    try:
        conn = _get_conn()
        cursor = conn.cursor()
        if not _table_exists(cursor, "VIEW_PO"):
            conn.close()
            return JsonResponse({'status': 'success', 'data': {'total_count': 0, 'total_amt': 0, 'by_month': [], 'by_custline': [], 'table_rows': []}})
        months = request.GET.get("months", "12")
        try:
            months_n = max(1, int(months))
        except Exception:
            months_n = 12
        days = months_n * 30
        date_col = "PO_DATE"
        dc = _safe_date_expr(date_col, use_try_cast=True)
        where = f"AND {date_col} IS NOT NULL AND LTRIM(RTRIM({date_col})) != '' AND {dc} IS NOT NULL AND {dc} >= (DATEADD(day, -{days}, CAST(GETDATE() AS DATE)))"
        cursor.execute(f"SELECT COUNT(*) FROM MES.VIEW_PO WHERE 1=1 {where}")
        total_count = cursor.fetchone()[0] or 0
        cursor.execute(f"""
            SELECT ROUND(SUM(TRY_CAST(PO_ITEM_AMT AS FLOAT)), 2) FROM MES.VIEW_PO WHERE 1=1 {where}
            AND PO_ITEM_AMT IS NOT NULL AND LTRIM(RTRIM(PO_ITEM_AMT)) != ''
        """)
        total_amt = cursor.fetchone()[0] or 0
        cursor.execute(f"""
            SELECT FORMAT(CAST({dc} AS DATE), 'yyyy-MM') as ym, COUNT(*) as cnt, ROUND(SUM(TRY_CAST(PO_ITEM_AMT AS FLOAT)), 0) as amt
            FROM MES.VIEW_PO WHERE 1=1 {where} AND (PO_ITEM_AMT IS NULL OR LTRIM(RTRIM(PO_ITEM_AMT)) = '' OR TRY_CAST(PO_ITEM_AMT AS FLOAT) IS NOT NULL)
            GROUP BY FORMAT(CAST({dc} AS DATE), 'yyyy-MM') ORDER BY ym ASC
        """)
        by_month = [{'month': row[0], 'count': row[1], 'amount': row[2] or 0} for row in cursor.fetchall()]
        cursor.execute(f"""
            SELECT CUSTLINE_NM, COUNT(*) as cnt FROM MES.VIEW_PO WHERE CUSTLINE_NM IS NOT NULL {where}
            GROUP BY CUSTLINE_NM ORDER BY cnt DESC OFFSET 0 ROWS FETCH NEXT 10 ROWS ONLY
        """)
        by_custline = [{'name': row[0], 'count': row[1]} for row in cursor.fetchall()]
        cursor.execute(f"""
            SELECT PO_NO, PO_DATE, CUSTLINE_NM, ITEM_CODE, PO_ITEM_QTY, PO_ITEM_AMT FROM MES.VIEW_PO WHERE 1=1 {where}
            ORDER BY PO_DATE DESC OFFSET 0 ROWS FETCH NEXT 5 ROWS ONLY
        """)
        table_rows = [{'po_no': r[0], 'po_date': r[1], 'custline': r[2], 'item': r[3], 'qty': r[4], 'amt': r[5]} for r in cursor.fetchall()]
        conn.close()
        return JsonResponse({'status': 'success', 'data': {'total_count': total_count, 'total_amt': total_amt, 'by_month': by_month, 'by_custline': by_custline, 'table_rows': table_rows}})
    except Exception as e:
        print(f"[ERROR] po-stats: {traceback.format_exc()}")
        return JsonResponse({'status': 'error', 'error': str(e)}, status=500)


@csrf_exempt
def get_sales_stats(request):
    """매출 건수·금액·납품처별 (KMC_BI_TSALESLIST), 기간 필터"""
    try:
        conn = _get_conn()
        cursor = conn.cursor()
        if not _table_exists(cursor, "KMC_BI_TSALESLIST", "ERP"):
            conn.close()
            return JsonResponse({'status': 'success', 'data': {'total_count': 0, 'total_amt': 0, 'by_month': [], 'by_cust': [], 'table_rows': []}})
        months = request.GET.get("months", "12")
        try:
            months_n = max(1, int(months))
        except Exception:
            months_n = 12
        days = months_n * 30
        date_col = "InvoiceDate"
        dc = _to_date_bi(date_col)
        where = f"AND {date_col} IS NOT NULL AND LTRIM(RTRIM(cast({date_col} as varchar))) != '' AND {dc} IS NOT NULL AND {dc} >= (DATEADD(day, -{days}, CAST(GETDATE() AS DATE)))"
        cursor.execute(f"SELECT COUNT(*) FROM ERP.KMC_BI_TSALESLIST WHERE 1=1 {where}")
        total_count = cursor.fetchone()[0] or 0
        amt_col = "CurAmt"
        cursor.execute(f"""
            SELECT ROUND(SUM(TRY_CAST({amt_col} AS FLOAT)), 2) FROM ERP.KMC_BI_TSALESLIST WHERE 1=1 {where}
            AND {amt_col} IS NOT NULL AND LTRIM(RTRIM(cast({amt_col} as varchar))) != ''
        """)
        total_amt = cursor.fetchone()[0] or 0
        cursor.execute(f"""
            SELECT FORMAT(CAST({dc} AS DATE), 'yyyy-MM') as ym, COUNT(*) as cnt, ROUND(SUM(TRY_CAST({amt_col} AS FLOAT)), 0) as amt
            FROM ERP.KMC_BI_TSALESLIST WHERE 1=1 {where}
            GROUP BY FORMAT(CAST({dc} AS DATE), 'yyyy-MM') ORDER BY ym ASC
        """)
        by_month = [{'month': row[0], 'count': row[1], 'amount': row[2] or 0} for row in cursor.fetchall()]
        cursor.execute(f"""
            SELECT ReqCustName, COUNT(*) as cnt FROM ERP.KMC_BI_TSALESLIST WHERE ReqCustName IS NOT NULL AND LTRIM(RTRIM(ReqCustName)) != '' {where}
            GROUP BY ReqCustName ORDER BY cnt DESC OFFSET 0 ROWS FETCH NEXT 10 ROWS ONLY
        """)
        by_cust = [{'name': row[0], 'count': row[1]} for row in cursor.fetchall()]
        cursor.execute(f"""
            SELECT InvoiceNo, InvoiceDate, ReqCustName, ItemName, Qty, CurAmt FROM ERP.KMC_BI_TSALESLIST WHERE 1=1 {where}
            ORDER BY InvoiceDate DESC OFFSET 0 ROWS FETCH NEXT 5 ROWS ONLY
        """)
        table_rows = [{'invoice': r[0], 'date': r[1], 'cust': r[2], 'item': r[3], 'qty': r[4], 'amt': r[5]} for r in cursor.fetchall()]
        conn.close()
        return JsonResponse({'status': 'success', 'data': {'total_count': total_count, 'total_amt': total_amt, 'by_month': by_month, 'by_cust': by_cust, 'table_rows': table_rows}})
    except Exception as e:
        print(f"[ERROR] sales-stats: {traceback.format_exc()}")
        return JsonResponse({'status': 'error', 'error': str(e)}, status=500)


@csrf_exempt
def get_stock_stats(request):
    """재고 현황 (사업부별·품목별), 표 위주"""
    try:
        conn = _get_conn()
        cursor = conn.cursor()
        if not _table_exists(cursor, "KMC_BI_VLGMATSTOCKLIST", "ERP"):
            conn.close()
            return JsonResponse({'status': 'success', 'data': {'by_biz': [], 'safety_alert': [], 'table_rows': []}})
        cursor.execute("""
            SELECT BizUnitName, COUNT(*) as cnt, ROUND(SUM(TRY_CAST(StockQty AS FLOAT)), 0) as stock
            FROM ERP.KMC_BI_VLGMATSTOCKLIST
            WHERE BizUnitName IS NOT NULL GROUP BY BizUnitName ORDER BY stock DESC
        """)
        by_biz = [{'name': row[0], 'count': row[1], 'stock': row[2] or 0} for row in cursor.fetchall()]
        cursor.execute("""
            SELECT ItemName, ItemNo, BizUnitName, StockQty, SafetyQty FROM ERP.KMC_BI_VLGMATSTOCKLIST
            WHERE SafetyQty IS NOT NULL AND LTRIM(RTRIM(SafetyQty)) != '' AND TRY_CAST(SafetyQty AS FLOAT) IS NOT NULL
            AND TRY_CAST(StockQty AS FLOAT) < TRY_CAST(SafetyQty AS FLOAT)
            ORDER BY TRY_CAST(StockQty AS FLOAT) ASC OFFSET 0 ROWS FETCH NEXT 30 ROWS ONLY
        """)
        safety_alert = [{'item': r[0], 'item_no': r[1], 'biz': r[2], 'stock': r[3], 'safety': r[4]} for r in cursor.fetchall()]
        cursor.execute("SELECT BizUnitName, ItemName, ItemNo, InQty, OutQty, StockQty, SafetyQty FROM ERP.KMC_BI_VLGMATSTOCKLIST ORDER BY TRY_CAST(StockQty AS FLOAT) DESC OFFSET 0 ROWS FETCH NEXT 100 ROWS ONLY")
        table_rows = [{'biz': r[0], 'item': r[1], 'item_no': r[2], 'in_qty': r[3], 'out_qty': r[4], 'stock': r[5], 'safety': r[6]} for r in cursor.fetchall()]
        conn.close()
        return JsonResponse({'status': 'success', 'data': {'by_biz': by_biz, 'safety_alert': safety_alert, 'table_rows': table_rows}})
    except Exception as e:
        print(f"[ERROR] stock-stats: {traceback.format_exc()}")
        return JsonResponse({'status': 'error', 'error': str(e)}, status=500)


@csrf_exempt
def get_inout_stats(request):
    """입출고 건수·월별 (기간 필터)"""
    try:
        conn = _get_conn()
        cursor = conn.cursor()
        if not _table_exists(cursor, "KMC_BI_VLGINOUTDAILYITEMLISTQUERY", "ERP"):
            conn.close()
            return JsonResponse({'status': 'success', 'data': {'total': 0, 'monthly': [], 'table_rows': []}})
        months = request.GET.get("months", "12")
        try:
            months_n = max(1, int(months))
        except Exception:
            months_n = 12
        days = months_n * 30
        date_col = "InOutDate"
        dc = _to_date_bi(date_col)
        where = f"AND {date_col} IS NOT NULL AND LTRIM(RTRIM(cast({date_col} as varchar))) != '' AND {dc} IS NOT NULL AND {dc} >= (DATEADD(day, -{days}, CAST(GETDATE() AS DATE)))"
        cursor.execute(f"SELECT COUNT(*) FROM ERP.KMC_BI_VLGINOUTDAILYITEMLISTQUERY WHERE 1=1 {where}")
        total = cursor.fetchone()[0] or 0
        cursor.execute(f"""
            SELECT FORMAT(CAST({dc} AS DATE), 'yyyy-MM') as ym, COUNT(*) as cnt
            FROM ERP.KMC_BI_VLGINOUTDAILYITEMLISTQUERY WHERE 1=1 {where}
            GROUP BY FORMAT(CAST({dc} AS DATE), 'yyyy-MM') ORDER BY ym ASC
        """)
        monthly = [{'month': row[0], 'count': row[1]} for row in cursor.fetchall()]
        cursor.execute(f"""
            SELECT InOutNo, InOutDate, BizUnitName, CustName, CompleteDate FROM ERP.KMC_BI_VLGINOUTDAILYITEMLISTQUERY WHERE 1=1 {where}
            ORDER BY InOutDate DESC OFFSET 0 ROWS FETCH NEXT 5 ROWS ONLY
        """)
        table_rows = [{'inout_no': r[0], 'date': r[1], 'biz': r[2], 'cust': r[3], 'complete': r[4]} for r in cursor.fetchall()]
        conn.close()
        return JsonResponse({'status': 'success', 'data': {'total': total, 'monthly': monthly, 'table_rows': table_rows}})
    except Exception as e:
        print(f"[ERROR] inout-stats: {traceback.format_exc()}")
        return JsonResponse({'status': 'error', 'error': str(e)}, status=500)


@csrf_exempt
def get_master_summary(request):
    """품목·부서·협력사·거래처·공정 건수 및 표"""
    try:
        conn = _get_conn()
        cursor = conn.cursor()
        result = {'counts': {}, 'tables': []}
        name_candidates = {'PRODUCT': ['ITEM_NM', 'ITEM_NAME'], 'DEPT': ['DEPT_NM'], 'VENDOR': ['VENDOR_NM', 'VENDOR_NAME'], 'CUST': ['CUST_NM', 'CUST_NAME'], 'PROC': ['PROC_NM']}
        for table in ['PRODUCT', 'DEPT', 'VENDOR', 'CUST', 'PROC']:
            if _table_exists(cursor, table, 'MES'):
                cursor.execute(f"SELECT COUNT(*) FROM [MES].[{table}]")
                result['counts'][table] = cursor.fetchone()[0] or 0
                cols = _get_table_columns(cursor, table)
                name_col = _pick_column(cols, name_candidates.get(table, []) + ['NAME', 'NM'])
                if name_col:
                    cursor.execute(f'SELECT [{name_col}] FROM [MES].[{table}] ORDER BY 1 OFFSET 0 ROWS FETCH NEXT 100 ROWS ONLY')
                    result['tables'].append({'table': table, 'rows': [[r[0]] for r in cursor.fetchall()], 'col': name_col})
        conn.close()
        return JsonResponse({'status': 'success', 'data': result})
    except Exception as e:
        print(f"[ERROR] master-summary: {traceback.format_exc()}")
        return JsonResponse({'status': 'error', 'error': str(e)}, status=500)
