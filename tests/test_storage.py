from storage import (
    add_expense,
    category_totals,
    connect,
    delete_expense,
    get_budget,
    list_expenses,
    month_total,
    set_budget,
)


def add_sample_expenses(db_path):
    """Two months of expenses used by the filter and total tests."""
    add_expense(db_path, "2026-11-28", 4000, "food")  # id 1
    add_expense(db_path, "2026-12-01", 80000, "housing")  # id 2
    add_expense(db_path, "2026-12-03", 2500, "transport")  # id 3
    add_expense(db_path, "2026-12-07", 1250, "food")  # id 4
    add_expense(db_path, "2026-12-09", 750, "food")  # id 5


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


def ids_of(expenses):
    return [expense["id"] for expense in expenses]


def test_list_filter_by_month(tmp_path):
    db_path = tmp_path / "test.db"
    add_sample_expenses(db_path)
    assert ids_of(list_expenses(db_path, month="2026-12")) == [2, 3, 4, 5]
    assert ids_of(list_expenses(db_path, month="2026-11")) == [1]


def test_list_filter_by_category(tmp_path):
    db_path = tmp_path / "test.db"
    add_sample_expenses(db_path)
    assert ids_of(list_expenses(db_path, category="food")) == [1, 4, 5]


def test_list_filter_by_month_and_category(tmp_path):
    db_path = tmp_path / "test.db"
    add_sample_expenses(db_path)
    assert ids_of(list_expenses(db_path, month="2026-12", category="food")) == [4, 5]
    assert list_expenses(db_path, month="2026-10", category="food") == []


def test_delete_removes_row_and_returns_it(tmp_path):
    db_path = tmp_path / "test.db"
    add_sample_expenses(db_path)

    deleted = delete_expense(db_path, 4)

    assert deleted["id"] == 4
    assert deleted["amount_pence"] == 1250
    assert deleted["category"] == "food"
    assert deleted["date"] == "2026-12-07"
    assert ids_of(list_expenses(db_path)) == [1, 2, 3, 5]


def test_delete_missing_id_returns_none(tmp_path):
    db_path = tmp_path / "test.db"
    add_sample_expenses(db_path)

    assert delete_expense(db_path, 99) is None
    assert len(list_expenses(db_path)) == 5


def test_month_total(tmp_path):
    db_path = tmp_path / "test.db"
    add_sample_expenses(db_path)
    assert month_total(db_path, "2026-12") == 84500
    assert month_total(db_path, "2026-11") == 4000
    assert month_total(db_path, "2026-10") == 0


def test_category_totals_largest_first_for_one_month(tmp_path):
    db_path = tmp_path / "test.db"
    add_sample_expenses(db_path)
    # November's food (4000) must not be counted in December.
    assert category_totals(db_path, "2026-12") == [
        ("housing", 80000),
        ("transport", 2500),
        ("food", 2000),
    ]
    assert category_totals(db_path, "2026-10") == []


def test_budget_unset_returns_none(tmp_path):
    assert get_budget(tmp_path / "test.db") is None


def test_budget_set_then_get(tmp_path):
    db_path = tmp_path / "test.db"
    set_budget(db_path, 100000)
    assert get_budget(db_path) == 100000


def test_budget_set_again_replaces(tmp_path):
    db_path = tmp_path / "test.db"
    set_budget(db_path, 100000)
    set_budget(db_path, 50050)
    assert get_budget(db_path) == 50050
