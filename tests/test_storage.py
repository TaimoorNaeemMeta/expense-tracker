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


def add_sample_expenses(database_url):
    """Two months of expenses used by the filter and total tests."""
    add_expense(database_url, "2026-11-28", 4000, "food")  # id 1
    add_expense(database_url, "2026-12-01", 80000, "housing")  # id 2
    add_expense(database_url, "2026-12-03", 2500, "transport")  # id 3
    add_expense(database_url, "2026-12-07", 1250, "food")  # id 4
    add_expense(database_url, "2026-12-09", 750, "food")  # id 5


def test_connect_creates_tables(database_url):
    # Start from a database with no tables at all.
    with connect(database_url) as connection:
        connection.execute("DROP TABLE expenses, settings")

    with connect(database_url) as connection:
        rows = connection.execute(
            "SELECT table_name FROM information_schema.tables WHERE table_schema = 'public'"
        ).fetchall()
    table_names = [row[0] for row in rows]
    assert "expenses" in table_names
    assert "settings" in table_names


def test_list_empty_database(database_url):
    assert list_expenses(database_url) == []


def test_add_then_list_returns_expense(database_url):
    new_id = add_expense(database_url, "2026-12-07", 1250, "food", "lunch", "cash")

    assert new_id == 1
    assert list_expenses(database_url) == [
        {
            "id": 1,
            "date": "2026-12-07",
            "amount_pence": 1250,
            "category": "food",
            "description": "lunch",
            "payment": "cash",
        }
    ]


def test_add_uses_defaults(database_url):
    add_expense(database_url, "2026-12-07", 500, "transport")

    expense = list_expenses(database_url)[0]
    assert expense["description"] == ""
    assert expense["payment"] == "card"


def test_list_sorted_by_date_then_id(database_url):
    add_expense(database_url, "2026-12-07", 100, "food")  # id 1
    add_expense(database_url, "2026-12-01", 200, "housing")  # id 2
    add_expense(database_url, "2026-12-07", 300, "fun")  # id 3, same date as id 1

    ids = [expense["id"] for expense in list_expenses(database_url)]
    assert ids == [2, 1, 3]


def test_data_survives_reopening(database_url):
    add_expense(database_url, "2026-12-07", 1250, "food")

    # Each call opens and closes the database, so this checks it was saved.
    assert len(list_expenses(database_url)) == 1
    assert len(list_expenses(database_url)) == 1


def ids_of(expenses):
    return [expense["id"] for expense in expenses]


def test_list_filter_by_month(database_url):
    add_sample_expenses(database_url)
    assert ids_of(list_expenses(database_url, month="2026-12")) == [2, 3, 4, 5]
    assert ids_of(list_expenses(database_url, month="2026-11")) == [1]


def test_list_filter_by_category(database_url):
    add_sample_expenses(database_url)
    assert ids_of(list_expenses(database_url, category="food")) == [1, 4, 5]


def test_list_filter_by_month_and_category(database_url):
    add_sample_expenses(database_url)
    assert ids_of(list_expenses(database_url, month="2026-12", category="food")) == [4, 5]
    assert list_expenses(database_url, month="2026-10", category="food") == []


def test_delete_removes_row_and_returns_it(database_url):
    add_sample_expenses(database_url)

    deleted = delete_expense(database_url, 4)

    assert deleted["id"] == 4
    assert deleted["amount_pence"] == 1250
    assert deleted["category"] == "food"
    assert deleted["date"] == "2026-12-07"
    assert ids_of(list_expenses(database_url)) == [1, 2, 3, 5]


def test_delete_missing_id_returns_none(database_url):
    add_sample_expenses(database_url)

    assert delete_expense(database_url, 99) is None
    assert len(list_expenses(database_url)) == 5


def test_month_total(database_url):
    add_sample_expenses(database_url)
    assert month_total(database_url, "2026-12") == 84500
    assert month_total(database_url, "2026-11") == 4000
    assert month_total(database_url, "2026-10") == 0


def test_category_totals_largest_first_for_one_month(database_url):
    add_sample_expenses(database_url)
    # November's food (4000) must not be counted in December.
    assert category_totals(database_url, "2026-12") == [
        ("housing", 80000),
        ("transport", 2500),
        ("food", 2000),
    ]
    assert category_totals(database_url, "2026-10") == []


def test_budget_unset_returns_none(database_url):
    assert get_budget(database_url) is None


def test_budget_set_then_get(database_url):
    set_budget(database_url, 100000)
    assert get_budget(database_url) == 100000


def test_budget_set_again_replaces(database_url):
    set_budget(database_url, 100000)
    set_budget(database_url, 50050)
    assert get_budget(database_url) == 50050
