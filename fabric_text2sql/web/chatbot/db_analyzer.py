from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from pathlib import Path

project_root = Path(__file__).resolve().parent.parent.parent

@csrf_exempt
def analyze_database(request):
    conn = None
    try:
        from core.fabric_client import get_connection
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT TABLE_SCHEMA, TABLE_NAME
            FROM INFORMATION_SCHEMA.TABLES
            WHERE TABLE_TYPE = 'BASE TABLE'
            ORDER BY TABLE_SCHEMA, TABLE_NAME
        """)
        all_tables = [(row[0], row[1]) for row in cursor.fetchall()]
        tables_info = []
        for schema_name, table_name in all_tables:
            quoted = f"[{schema_name}].[{table_name}]"
            try:
                cursor.execute(f"SELECT COUNT(*) FROM {quoted}")
                row_count = cursor.fetchone()[0]
            except Exception:
                continue
            if row_count == 0:
                continue
            try:
                cursor.execute("""
                    SELECT COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS
                    WHERE TABLE_SCHEMA = ? AND TABLE_NAME = ?
                    ORDER BY ORDINAL_POSITION
                """, (schema_name, table_name))
                columns = [row[0] for row in cursor.fetchall()]
            except Exception:
                columns = []
            try:
                cursor.execute(f"SELECT TOP 1 * FROM {quoted}")
                sample = cursor.fetchone()
                sample = list(sample) if sample else []
            except Exception:
                sample = []
            tables_info.append({
                'name': f"{schema_name}.{table_name}",
                'row_count': row_count,
                'columns': columns,
                'sample': sample
            })
        tables_info.sort(key=lambda x: x['row_count'], reverse=True)
        conn.close()
        return JsonResponse({
            'status': 'success',
            'total_tables': len(all_tables),
            'tables_with_data': len(tables_info),
            'tables': tables_info
        })
    except Exception as e:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass
        return JsonResponse({
            'status': 'error',
            'error': str(e)
        }, status=500)
