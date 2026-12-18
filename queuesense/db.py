import os
import sqlite3
from pathlib import Path

def connect():
    path = Path(os.getenv('DATABASE_PATH', 'instance/queuesense.db')).expanduser()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA foreign_keys=ON')
    conn.execute('PRAGMA busy_timeout=15000')
    return conn

def init_db():
    with connect() as conn:
        conn.execute('''CREATE TABLE IF NOT EXISTS patients(
            id INTEGER PRIMARY KEY AUTOINCREMENT, visit_id TEXT UNIQUE,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP, name TEXT, age INTEGER,
            sex TEXT, complaint TEXT, level INTEGER, department TEXT, flags TEXT,
            confidence REAL, status TEXT DEFAULT 'Waiting', override_note TEXT,
            model_level INTEGER, model_department TEXT, reasons TEXT)''')
        conn.execute('CREATE INDEX IF NOT EXISTS idx_patient_queue ON patients(status,level,created_at)')
