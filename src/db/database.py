import sqlite3
import logging

logger = logging.getLogger(__name__)

DB_FILE = "database.db"


def create_table():
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS applicants (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            phone TEXT,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()
    conn.close()
    logger.info("Applicants table ensured.")


def insert_or_update_applicant(name: str, email: str, phone: str):
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()

    cursor.execute("SELECT id FROM applicants WHERE email = ?", (email,))
    existing = cursor.fetchone()

    if existing:
        cursor.execute(
            """
            UPDATE applicants
            SET name = ?, phone = ?, created_at = CURRENT_TIMESTAMP
            WHERE email = ?
            """,
            (name, phone, email)
        )
        logger.info(f"Updated applicant: {name}, {email}")
    else:
        cursor.execute(
            """
            INSERT INTO applicants (name, email, phone)
            VALUES (?, ?, ?)
            """,
            (name, email, phone)
        )
        logger.info(f"Inserted applicant: {name}, {email}")

    conn.commit()
    conn.close()


def fetch_applicants_last_n_days(days: int):
    """
    Fetch applicants created in the last N days
    """
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()

    cursor.execute(
        """
        SELECT *
        FROM applicants
        WHERE created_at >= datetime('now', ?)
        ORDER BY created_at DESC
        """,
        (f"-{days} days",)
    )

    rows = cursor.fetchall()
    conn.close()
    return rows
