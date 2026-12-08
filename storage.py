"""Database helpers: everything that talks to PostgreSQL lives here.

Every function takes the database URL as its first argument (for example
postgresql://expenses:expenses@localhost:5432/expenses), so the tests can use
a separate test database instead of the real one.
Nothing in this file prints anything; it only returns values.
"""

import psycopg

# The table layouts from SPEC.md section 2.5.
CREATE_EXPENSES_TABLE = """
CREATE TABLE IF NOT EXISTS expenses (
    id           SERIAL  PRIMARY KEY,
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


def connect(database_url):
    """Open the database and make sure both tables exist.

    The tables are created the first time, so an empty database
    never breaks the program.

    Use it as "with connect(url) as connection:". When the with-block ends,
    the changes are saved (committed) and the connection is closed.
    """
    connection = psycopg.connect(database_url)
    connection.execute(CREATE_EXPENSES_TABLE)
    connection.execute(CREATE_SETTINGS_TABLE)
    connection.commit()
    return connection


def add_expense(database_url, date, amount_pence, category, description="", payment="card"):
    """Save one expense and return its new ID.

    The values must already be checked: amount in pence (from parse_amount),
    category and payment in lowercase, date as 'YYYY-MM-DD'.
    """
    with connect(database_url) as connection:
        row = connection.execute(
            "INSERT INTO expenses (date, amount_pence, category, description, payment) "
            "VALUES (%s, %s, %s, %s, %s) RETURNING id",
            (date, amount_pence, category, description, payment),
        ).fetchone()
    return row[0]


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


def list_expenses(database_url, month=None, category=None):
    """Return expenses as a list of dicts, oldest date first (then by ID).

    month ('YYYY-MM') and category are optional filters and can be combined.
    """
    conditions = []
    values = []
    if month is not None:
        conditions.append("substr(date, 1, 7) = %s")
        values.append(month)
    if category is not None:
        conditions.append("category = %s")
        values.append(category)

    sql = SELECT_COLUMNS
    if conditions:
        sql += " WHERE " + " AND ".join(conditions)
    sql += " ORDER BY date, id"

    with connect(database_url) as connection:
        rows = connection.execute(sql, values).fetchall()

    return [_row_to_dict(row) for row in rows]


def delete_expense(database_url, expense_id):
    """Delete one expense. Return it as a dict, or None if the ID doesn't exist."""
    with connect(database_url) as connection:
        row = connection.execute(SELECT_COLUMNS + " WHERE id = %s", (expense_id,)).fetchone()
        if row is None:
            return None
        connection.execute("DELETE FROM expenses WHERE id = %s", (expense_id,))
    return _row_to_dict(row)


def month_total(database_url, month):
    """Return the total spent in a month ('YYYY-MM'), in pence. 0 if nothing."""
    with connect(database_url) as connection:
        row = connection.execute(
            "SELECT COALESCE(SUM(amount_pence), 0) FROM expenses WHERE substr(date, 1, 7) = %s",
            (month,),
        ).fetchone()
    return row[0]


def category_totals(database_url, month):
    """Return [(category, pence), ...] for a month, largest total first."""
    with connect(database_url) as connection:
        rows = connection.execute(
            "SELECT category, SUM(amount_pence) AS total FROM expenses "
            "WHERE substr(date, 1, 7) = %s "
            "GROUP BY category ORDER BY total DESC, category",
            (month,),
        ).fetchall()
    return [(row[0], row[1]) for row in rows]


# The budget is one row in the settings table, stored under this key.
BUDGET_KEY = "monthly_budget_pence"


def get_budget(database_url):
    """Return the monthly budget in pence, or None if no budget is set."""
    with connect(database_url) as connection:
        row = connection.execute(
            "SELECT value FROM settings WHERE key = %s", (BUDGET_KEY,)
        ).fetchone()
    if row is None:
        return None
    return int(row[0])


def set_budget(database_url, pence):
    """Save the monthly budget in pence, replacing any previous budget."""
    with connect(database_url) as connection:
        # If the key is already there, update its value instead of failing.
        connection.execute(
            "INSERT INTO settings (key, value) VALUES (%s, %s) "
            "ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value",
            (BUDGET_KEY, str(pence)),
        )
