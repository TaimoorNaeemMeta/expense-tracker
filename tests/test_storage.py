from storage import add_expense, connect, list_expenses


def test_connect_creates_tables(tmp_path):
    db_path = tmp_path / "test.db"
    connection = connect(db_path)
    try:
        rows = connection.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'"
        ).fetchall()
    finally:
        connection.close()
    table_names = [row[0] for row in rows]
    assert "expenses" in table_names
    assert "settings" in table_names


def test_list_empty_database(tmp_path):
    assert list_expenses(tmp_path / "test.db") == []


def test_add_then_list_returns_expense(tmp_path):
    db_path = tmp_path / "test.db"
    new_id = add_expense(db_path, "2026-12-07", 1250, "food", "lunch", "cash")

    assert new_id == 1
    assert list_expenses(db_path) == [
        {
            "id": 1,
            "date": "2026-12-07",
            "amount_pence": 1250,
            "category": "food",
            "description": "lunch",
            "payment": "cash",
        }
    ]


def test_add_uses_defaults(tmp_path):
    db_path = tmp_path / "test.db"
    add_expense(db_path, "2026-12-07", 500, "transport")

    expense = list_expenses(db_path)[0]
    assert expense["description"] == ""
    assert expense["payment"] == "card"


def test_list_sorted_by_date_then_id(tmp_path):
    db_path = tmp_path / "test.db"
    add_expense(db_path, "2026-12-07", 100, "food")  # id 1
    add_expense(db_path, "2026-12-01", 200, "housing")  # id 2
    add_expense(db_path, "2026-12-07", 300, "fun")  # id 3, same date as id 1

    ids = [expense["id"] for expense in list_expenses(db_path)]
    assert ids == [2, 1, 3]


def test_data_survives_reopening(tmp_path):
    db_path = tmp_path / "test.db"
    add_expense(db_path, "2026-12-07", 1250, "food")

    # Each call opens and closes the database, so this checks it was saved.
    assert len(list_expenses(db_path)) == 1
    assert len(list_expenses(db_path)) == 1
