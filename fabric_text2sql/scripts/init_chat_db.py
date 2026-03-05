import sqlite3
from pathlib import Path


def init_chat_history_db():
    project_root = Path(__file__).resolve().parent.parent
    data_dir = project_root / 'data'
    data_dir.mkdir(exist_ok=True)
    db_path = data_dir / 'chat_history.db'
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS chat_sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            created_at TIMESTAMP NOT NULL,
            updated_at TIMESTAMP NOT NULL
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS chat_messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id INTEGER NOT NULL,
            role TEXT NOT NULL CHECK(role IN ('user', 'assistant')),
            content TEXT NOT NULL,
            sql_query TEXT,
            created_at TIMESTAMP NOT NULL,
            FOREIGN KEY (session_id) REFERENCES chat_sessions(id) ON DELETE CASCADE
        )
    ''')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_session_id ON chat_messages(session_id)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_created_at ON chat_sessions(created_at DESC)')
    try:
        cursor.execute("ALTER TABLE chat_sessions ADD COLUMN category TEXT NOT NULL DEFAULT 'production'")
    except sqlite3.OperationalError:
        pass
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_chat_sessions_category ON chat_sessions(category)')
    conn.commit()
    conn.close()


if __name__ == '__main__':
    init_chat_history_db()
