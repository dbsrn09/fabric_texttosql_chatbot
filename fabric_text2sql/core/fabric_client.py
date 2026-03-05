import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / '.env')

def get_connection():
    import pyodbc
    server = os.getenv('FABRIC_SERVER', '')
    database = os.getenv('FABRIC_DATABASE', '')
    conn_str = (
        f"DRIVER={{ODBC Driver 18 for SQL Server}};"
        f"SERVER={server};DATABASE={database};"
        "Authentication=ActiveDirectoryInteractive;"
        "Encrypt=yes;TrustServerCertificate=no;"
    )
    return pyodbc.connect(conn_str)

def execute_sql(sql):
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(sql)
        columns = [d[0] for d in cursor.description] if cursor.description else []
        rows = cursor.fetchall()
        conn.close()
        return {'success': True, 'columns': columns, 'rows': rows, 'row_count': len(rows)}
    except Exception as e:
        return {'success': False, 'error': str(e)}
