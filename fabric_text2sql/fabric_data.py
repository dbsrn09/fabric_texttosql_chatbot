import os
import pyodbc
import pandas as pd
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent / '.env')

server = os.getenv('FABRIC_SERVER', '')
database = os.getenv('FABRIC_DATABASE', '')

conn_str = f"""
DRIVER={{ODBC Driver 18 for SQL Server}};
SERVER={server};
DATABASE={database};
Authentication=ActiveDirectoryInteractive;
Encrypt=yes;
TrustServerCertificate=no;
"""
 
conn = pyodbc.connect(conn_str)
 
# 테이블 목록 조회
tables_query = """
SELECT
    TABLE_SCHEMA,
    TABLE_NAME
FROM INFORMATION_SCHEMA.TABLES
WHERE TABLE_TYPE = 'BASE TABLE'
ORDER BY TABLE_SCHEMA, TABLE_NAME
"""
 
df_tables = pd.read_sql(tables_query, conn)
pd.set_option("display.max_rows", None)
print(df_tables)