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
        # Create table if not exists
        conn.execute("""
            CREATE TABLE IF NOT EXISTS applicants (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL,
                phone TEXT,
                linkedin TEXT,
                user_github TEXT,
                task_repo TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Get existing columns
        existing_columns = {row["name"] for row in conn.execute("PRAGMA table_info(applicants)")}
        
        # Add missing columns dynamically
        if "user_github" not in existing_columns:
            conn.execute("ALTER TABLE applicants ADD COLUMN user_github TEXT")
        if "task_repo" not in existing_columns:
            conn.execute("ALTER TABLE applicants ADD COLUMN task_repo TEXT")
        if "created_at" not in existing_columns:
            conn.execute("ALTER TABLE applicants ADD COLUMN created_at TEXT DEFAULT CURRENT_TIMESTAMP")

        conn.commit()



def insert_or_update_applicant(name, email, phone=None, linkedin=None, user_github=None, task_repo=None):
    email = email.lower().strip()

    with get_db_connection() as conn:
        cur = conn.cursor()
        cur.execute("SELECT id FROM applicants WHERE email = ?", (email,))
        row = cur.fetchone()

        if row:
            # UPDATE existing applicant
            cur.execute("""
                UPDATE applicants
                SET name = ?,
                    phone = ?,
                    linkedin = ?,
                    user_github = ?,
                    task_repo = ?
                WHERE email = ?
            """, (name, phone, linkedin, user_github, task_repo, email))
        else:
            # INSERT new applicant
            cur.execute("""
                INSERT INTO applicants (name, email, phone, linkedin, user_github, task_repo)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (name, email, phone, linkedin, user_github, task_repo))

        conn.commit()



def fetch_applicants_last_n_days(days):
    with get_db_connection() as conn:
        return conn.execute("""
            SELECT
                id,
                name,
                email,
                phone,
                linkedin,
                user_github,
                task_repo,
                created_at
            FROM applicants
            WHERE created_at >= datetime('now', ?)
            ORDER BY created_at DESC
        """, (f"-{days} days",)).fetchall()



def fetch_all_applicants():
    with get_db_connection() as conn:
        return conn.execute("""
            SELECT *
            FROM applicants
            ORDER BY created_at DESC
        """).fetchall()


def delete_all_applicants():
    """
    Delete all records from applicants table
    """
    with get_db_connection() as conn:
        conn.execute("DELETE FROM applicants")
        conn.commit()
