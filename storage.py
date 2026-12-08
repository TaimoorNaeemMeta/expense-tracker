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


SELECT_COLUMNS = "SELECT id, date, amount_pence, category, description, payment FROM expenses"


def _row_to_dict(row):
    """Turn one database row (a tuple) into a dict with named fields."""
    return {
        "id": row[0],
        "date": row[1],
        "amount_pence": row[2],
        "category": row[3],
        "description": row[4],
        "payment": row[5],
    }


def list_expenses(db_path, month=None, category=None):
    """Return expenses as a list of dicts, oldest date first (then by ID).

    month ('YYYY-MM') and category are optional filters and can be combined.
    """
    conditions = []
    values = []
    if month is not None:
        conditions.append("substr(date, 1, 7) = ?")
        values.append(month)
    if category is not None:
        conditions.append("category = ?")
        values.append(category)

    sql = SELECT_COLUMNS
    if conditions:
        sql += " WHERE " + " AND ".join(conditions)
    sql += " ORDER BY date, id"

    connection = connect(db_path)
    try:
        rows = connection.execute(sql, values).fetchall()
    finally:
        connection.close()

    return [_row_to_dict(row) for row in rows]


def delete_expense(db_path, expense_id):
    """Delete one expense. Return it as a dict, or None if the ID doesn't exist."""
    connection = connect(db_path)
    try:
        row = connection.execute(SELECT_COLUMNS + " WHERE id = ?", (expense_id,)).fetchone()
        if row is None:
            return None
        connection.execute("DELETE FROM expenses WHERE id = ?", (expense_id,))
        connection.commit()
        return _row_to_dict(row)
    finally:
        connection.close()


def month_total(db_path, month):
    """Return the total spent in a month ('YYYY-MM'), in pence. 0 if nothing."""
    connection = connect(db_path)
    try:
        row = connection.execute(
            "SELECT COALESCE(SUM(amount_pence), 0) FROM expenses WHERE substr(date, 1, 7) = ?",
            (month,),
        ).fetchone()
    finally:
        connection.close()
    return row[0]


def category_totals(db_path, month):
    """Return [(category, pence), ...] for a month, largest total first."""
    connection = connect(db_path)
    try:
        rows = connection.execute(
            "SELECT category, SUM(amount_pence) AS total FROM expenses "
            "WHERE substr(date, 1, 7) = ? "
            "GROUP BY category ORDER BY total DESC, category",
            (month,),
        ).fetchall()
    finally:
        connection.close()
    return [(row[0], row[1]) for row in rows]


# The budget is one row in the settings table, stored under this key.
BUDGET_KEY = "monthly_budget_pence"


def get_budget(db_path):
    """Return the monthly budget in pence, or None if no budget is set."""
    connection = connect(db_path)
    try:
        row = connection.execute(
            "SELECT value FROM settings WHERE key = ?", (BUDGET_KEY,)
        ).fetchone()
    finally:
        connection.close()
    if row is None:
        return None
    return int(row[0])


def set_budget(db_path, pence):
    """Save the monthly budget in pence, replacing any previous budget."""
    connection = connect(db_path)
    try:
        connection.execute(
            "INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)",
            (BUDGET_KEY, str(pence)),
        )
        connection.commit()
    finally:
        connection.close()
