import sqlite3
import os
from contextlib import contextmanager

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_DIR = os.path.join(BASE_DIR, "data")
DB_FILE = os.path.join(DB_DIR, "database.db")
os.makedirs(DB_DIR, exist_ok=True)


@contextmanager
def get_db_connection():
    conn = sqlite3.connect(DB_FILE, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()


def create_table():
    with get_db_connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS applicants (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL,
                phone TEXT,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.commit()


def insert_or_update_applicant(name, email, phone):
    email = email.lower().strip()
    with get_db_connection() as conn:
        cur = conn.cursor()
        cur.execute("SELECT id FROM applicants WHERE email = ?", (email,))
        row = cur.fetchone()

        if row:
            cur.execute("""
                UPDATE applicants
                SET name=?, phone=?, created_at=CURRENT_TIMESTAMP
                WHERE email=?
            """, (name, phone, email))
        else:
            cur.execute("""
                INSERT INTO applicants (name, email, phone)
                VALUES (?, ?, ?)
            """, (name, email, phone))
        conn.commit()


def fetch_applicants_last_n_days(days):
    with get_db_connection() as conn:
        return conn.execute("""
            SELECT * FROM applicants
            WHERE created_at >= datetime('now', ?)
            ORDER BY created_at DESC
        """, (f"-{days} days",)).fetchall()


def fetch_all_applicants():
    with get_db_connection() as conn:
        return conn.execute("SELECT * FROM applicants").fetchall()


def delete_all_applicants():
    """
    Delete all records from applicants table
    """
    with get_db_connection() as conn:
        conn.execute("DELETE FROM applicants")
        conn.commit()
