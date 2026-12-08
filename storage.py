"""Database helpers: everything that talks to SQLite lives here.

Every function takes the database file path as its first argument, so the
tests can use a temporary database instead of the real expenses.db.
Nothing in this file prints anything; it only returns values.
"""

import sqlite3

# The table layouts from SPEC.md section 2.5.
CREATE_EXPENSES_TABLE = """
CREATE TABLE IF NOT EXISTS expenses (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    date         TEXT    NOT NULL,
    amount_pence INTEGER NOT NULL,
    category     TEXT    NOT NULL,
    description  TEXT    NOT NULL DEFAULT '',
    payment      TEXT    NOT NULL
)
"""

CREATE_SETTINGS_TABLE = """
CREATE TABLE IF NOT EXISTS settings (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
)
"""


def connect(db_path):
    """Open the database and make sure both tables exist.

    The file and tables are created the first time, so deleting
    expenses.db never breaks the program.
    """
    connection = sqlite3.connect(db_path)
    connection.execute(CREATE_EXPENSES_TABLE)
    connection.execute(CREATE_SETTINGS_TABLE)
    connection.commit()
    return connection


def add_expense(db_path, date, amount_pence, category, description="", payment="card"):
    """Save one expense and return its new ID.

    The values must already be checked: amount in pence (from parse_amount),
    category and payment in lowercase, date as 'YYYY-MM-DD'.
    """
    connection = connect(db_path)
    try:
        cursor = connection.execute(
            "INSERT INTO expenses (date, amount_pence, category, description, payment) "
            "VALUES (?, ?, ?, ?, ?)",
            (date, amount_pence, category, description, payment),
        )
        connection.commit()
        return cursor.lastrowid
    finally:
        connection.close()


def list_expenses(db_path):
    """Return every expense, oldest date first (then by ID), as a list of dicts."""
    connection = connect(db_path)
    try:
        rows = connection.execute(
            "SELECT id, date, amount_pence, category, description, payment "
            "FROM expenses ORDER BY date, id"
        ).fetchall()
    finally:
        connection.close()

    expenses = []
    for row in rows:
        expenses.append(
            {
                "id": row[0],
                "date": row[1],
                "amount_pence": row[2],
                "category": row[3],
                "description": row[4],
                "payment": row[5],
            }
        )
    return expenses
