import os
import subprocess
import sys
from pathlib import Path

PROJECT_FOLDER = Path(__file__).parent.parent


def run(tmp_path, *args):
    env = {**os.environ, "EXPENSES_DB": str(tmp_path / "test.db"), "PYTHONIOENCODING": "utf-8"}
    return subprocess.run(
        [sys.executable, "expenses.py", *args],
        capture_output=True, text=True, encoding="utf-8", env=env,
        cwd=PROJECT_FOLDER,
    )


def test_add_then_list(tmp_path):
    added = run(tmp_path, "add", "12.50", "food", "--date", "2026-12-07", "--desc", "lunch", "--pay", "cash")
    listed = run(tmp_path, "list")

    assert added.returncode == 0
    assert listed.returncode == 0
    assert "Added expense #1: £12.50 food (cash) on 2026-12-07" in added.stdout

    lines = listed.stdout.strip().splitlines()
    rows = [line for line in lines if "2026-12-07" in line]
    assert len(rows) == 1
    for part in ["food", "cash", "£12.50", "lunch"]:
        assert part in rows[0]
    assert lines[-1] == "1 expense, total £12.50"


def add_december_and_november(tmp_path):
    run(tmp_path, "add", "40", "food", "--date", "2026-11-28", "--desc", "groceries")
    run(tmp_path, "add", "800", "housing", "--date", "2026-12-01", "--desc", "rent", "--pay", "bank")
    run(tmp_path, "add", "25", "transport", "--date", "2026-12-03", "--desc", "bus pass")
    run(tmp_path, "add", "12.50", "food", "--date", "2026-12-07", "--desc", "lunch with Sam", "--pay", "cash")


def test_list_filter_by_month(tmp_path):
    add_december_and_november(tmp_path)
    result = run(tmp_path, "list", "--month", "2026-12")

    assert result.returncode == 0
    assert "groceries" not in result.stdout
    assert "rent" in result.stdout
    assert result.stdout.strip().splitlines()[-1] == "3 expenses, total £837.50"


def test_list_filter_by_category(tmp_path):
    add_december_and_november(tmp_path)
    result = run(tmp_path, "list", "--category", "Food")

    assert result.returncode == 0
    assert "groceries" in result.stdout
    assert "lunch with Sam" in result.stdout
    assert "rent" not in result.stdout
    assert result.stdout.strip().splitlines()[-1] == "2 expenses, total £52.50"


def test_list_no_matches(tmp_path):
    add_december_and_november(tmp_path)
    result = run(tmp_path, "list", "--month", "2025-01")

    assert result.returncode == 0
    assert result.stdout.strip() == "No expenses found."


def test_delete(tmp_path):
    add_december_and_november(tmp_path)
    result = run(tmp_path, "delete", "4")

    assert result.returncode == 0
    assert result.stdout.strip() == "Deleted expense #4: £12.50 food on 2026-12-07"
    assert "lunch with Sam" not in run(tmp_path, "list").stdout


def test_delete_unknown_id(tmp_path):
    result = run(tmp_path, "delete", "99")

    assert result.returncode == 1
    assert result.stderr.strip() == "Error: no expense with ID 99."
    assert "Traceback" not in result.stderr


def test_summary(tmp_path):
    add_december_and_november(tmp_path)
    result = run(tmp_path, "summary", "--month", "2026-12")

    assert result.returncode == 0
    assert result.stdout.splitlines() == [
        "Summary for December 2026",
        "  housing     £800.00",
        "  transport    £25.00",
        "  food         £12.50",
        "  ----------------------",
        "  Total       £837.50",
        "No budget set. Use 'budget AMOUNT' to set one.",
    ]


def test_summary_under_budget(tmp_path):
    add_december_and_november(tmp_path)
    run(tmp_path, "budget", "1000")
    result = run(tmp_path, "summary", "--month", "2026-12")

    assert result.returncode == 0
    assert result.stdout.splitlines()[-1] == "Budget: £1,000.00 — £162.50 left (84% used)"


def test_summary_over_budget(tmp_path):
    run(tmp_path, "budget", "1000")
    run(tmp_path, "add", "1042.50", "housing", "--date", "2026-12-01")
    result = run(tmp_path, "summary", "--month", "2026-12")

    assert result.returncode == 0
    assert result.stdout.splitlines()[-1] == "Budget: £1,000.00 — OVER by £42.50 (104% used)"


def test_summary_empty_month(tmp_path):
    result = run(tmp_path, "summary", "--month", "2026-12")

    assert result.returncode == 0
    assert result.stdout.strip() == "No expenses for December 2026."


def test_bad_month(tmp_path):
    result = run(tmp_path, "list", "--month", "2026-13")

    assert result.returncode == 1
    assert result.stderr.strip() == "Error: month must be YYYY-MM, e.g. 2026-12"


AMOUNT_ERROR = "Error: amount must be a positive number with at most 2 decimals, e.g. 12.50"


def assert_error(result, message):
    """The program failed the way SPEC.md section 4 says it should."""
    assert result.returncode == 1
    assert result.stderr.strip() == message
    assert "Traceback" not in result.stderr


def test_bad_amount(tmp_path):
    assert_error(run(tmp_path, "add", "abc", "food"), AMOUNT_ERROR)


def test_unknown_category(tmp_path):
    assert_error(
        run(tmp_path, "add", "5", "snacks"),
        "Error: unknown category 'snacks'. Choose from: food, transport, housing, bills, fun, health, other",
    )


def test_unknown_payment_method(tmp_path):
    assert_error(
        run(tmp_path, "add", "5", "food", "--pay", "paypal"),
        "Error: unknown payment method 'paypal'. Choose from: cash, card, bank",
    )


def test_bad_date(tmp_path):
    assert_error(
        run(tmp_path, "add", "5", "food", "--date", "2026-02-30"),
        "Error: date must be YYYY-MM-DD, e.g. 2026-12-07",
    )


def test_bad_input_saves_nothing(tmp_path):
    run(tmp_path, "add", "5", "snacks")
    assert run(tmp_path, "list").stdout.strip() == "No expenses found."


def test_argparse_error_is_one_line(tmp_path):
    result = run(tmp_path, "delete", "abc")

    assert result.returncode == 1
    assert result.stderr.startswith("Error: ")
    assert len(result.stderr.strip().splitlines()) == 1


def test_budget_not_set(tmp_path):
    result = run(tmp_path, "budget")

    assert result.returncode == 0
    assert result.stdout.strip() == "No budget set."


def test_budget_set_then_show(tmp_path):
    set_result = run(tmp_path, "budget", "1000")
    show_result = run(tmp_path, "budget")

    assert set_result.returncode == 0
    assert set_result.stdout.strip() == "Monthly budget set to £1,000.00."
    assert show_result.stdout.strip() == "Monthly budget: £1,000.00"


def test_budget_bad_amounts(tmp_path):
    for bad in ["0", "-50", "abc", "10.999"]:
        assert_error(run(tmp_path, "budget", bad), AMOUNT_ERROR)
    assert run(tmp_path, "budget").stdout.strip() == "No budget set."


def test_add_warns_when_over_budget(tmp_path):
    run(tmp_path, "budget", "1000")
    under = run(tmp_path, "add", "800", "housing", "--date", "2026-12-01")
    over = run(tmp_path, "add", "242.50", "fun", "--date", "2026-12-05")

    assert "Warning" not in under.stdout
    assert over.returncode == 0
    assert over.stdout.splitlines() == [
        "Added expense #2: £242.50 fun (card) on 2026-12-05",
        "Warning: December 2026 spending is £1,042.50, over your £1,000.00 budget by £42.50.",
    ]


def test_no_warning_without_budget(tmp_path):
    result = run(tmp_path, "add", "5000", "housing", "--date", "2026-12-01")
    assert "Warning" not in result.stdout
