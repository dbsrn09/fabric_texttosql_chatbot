"""채팅 히스토리 DB"""
import sqlite3
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core.utils import get_kst_now

DB_PATH = PROJECT_ROOT / 'data' / 'chat_history.db'


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def create_session(title=None, category='production'):
    if not title:
        title = "새 채팅"
    conn = get_connection()
    cursor = conn.cursor()
    kst_now = get_kst_now()
    try:
        cursor.execute(
            'INSERT INTO chat_sessions (title, created_at, updated_at, category) VALUES (?, ?, ?, ?)',
            (title, kst_now, kst_now, category)
        )
    except sqlite3.OperationalError:
        cursor.execute(
            'INSERT INTO chat_sessions (title, created_at, updated_at) VALUES (?, ?, ?)',
            (title, kst_now, kst_now)
        )
    session_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return session_id


def get_sessions(category=None, limit=50):
    conn = get_connection()
    cursor = conn.cursor()
    try:
        if category:
            cursor.execute('''
                SELECT s.id, s.title, s.created_at, s.updated_at, COUNT(m.id) as message_count
                FROM chat_sessions s
                LEFT JOIN chat_messages m ON s.id = m.session_id
                WHERE s.category = ?
                GROUP BY s.id
                ORDER BY s.updated_at DESC
                LIMIT ?
            ''', (category, limit))
        else:
            cursor.execute('''
                SELECT s.id, s.title, s.created_at, s.updated_at, COUNT(m.id) as message_count
                FROM chat_sessions s
                LEFT JOIN chat_messages m ON s.id = m.session_id
                GROUP BY s.id
                ORDER BY s.updated_at DESC
                LIMIT ?
            ''', (limit,))
    except sqlite3.OperationalError:
        cursor.execute('''
            SELECT s.id, s.title, s.created_at, s.updated_at, COUNT(m.id) as message_count
            FROM chat_sessions s
            LEFT JOIN chat_messages m ON s.id = m.session_id
            GROUP BY s.id
            ORDER BY s.updated_at DESC
            LIMIT ?
        ''', (limit,))
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]


def get_session_messages(session_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT id, role, content, sql_query, created_at
        FROM chat_messages WHERE session_id = ?
        ORDER BY created_at ASC
    ''', (session_id,))
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]


def save_message(session_id, role, content, sql_query=None):
    conn = get_connection()
    cursor = conn.cursor()
    kst_now = get_kst_now()
    cursor.execute('''
        INSERT INTO chat_messages (session_id, role, content, sql_query, created_at)
        VALUES (?, ?, ?, ?, ?)
    ''', (session_id, role, content, sql_query, kst_now))
    message_id = cursor.lastrowid
    cursor.execute('UPDATE chat_sessions SET updated_at = ? WHERE id = ?', (kst_now, session_id))
    conn.commit()
    conn.close()
    return message_id


def delete_session(session_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('DELETE FROM chat_sessions WHERE id = ?', (session_id,))
    conn.commit()
    conn.close()


def get_session_info(session_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT id, title, created_at, updated_at FROM chat_sessions WHERE id = ?', (session_id,))
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None


def update_session_title_if_new(session_id, title, max_len=50):
    if not title or not str(title).strip():
        return
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT title FROM chat_sessions WHERE id = ?', (session_id,))
    row = cursor.fetchone()
    if row and (row[0] or '').strip() == '새 채팅':
        new_title = (str(title).strip()[:max_len])
        kst_now = get_kst_now()
        cursor.execute('UPDATE chat_sessions SET title = ?, updated_at = ? WHERE id = ?', (new_title, kst_now, session_id))
        conn.commit()
    conn.close()
