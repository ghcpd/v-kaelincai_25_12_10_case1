import sqlite3
import threading
import os

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
DB_PATH = os.path.join(BASE_DIR, 'data', 'appointments.db')
# ensure directory exists
os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
_db_lock = threading.Lock()

def init_db():
    with _db_lock:
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute('''
            CREATE TABLE IF NOT EXISTS appointments (
                id TEXT PRIMARY KEY,
                request_id TEXT,
                customer TEXT,
                timeslot TEXT,
                status TEXT,
                metadata TEXT
            )
        ''')
        c.execute('''
            CREATE TABLE IF NOT EXISTS outbox (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                appointment_id TEXT,
                event_type TEXT,
                payload TEXT,
                dispatched INTEGER DEFAULT 0
            )
        ''')
        # ensure clean state (helpful for tests) - remove any existing rows
        c.execute('DELETE FROM appointments')
        c.execute('DELETE FROM outbox')
        conn.commit()
        conn.close()


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    return conn
