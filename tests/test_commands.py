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
    ]


def test_summary_empty_month(tmp_path):
    result = run(tmp_path, "summary", "--month", "2026-12")

    assert result.returncode == 0
    assert result.stdout.strip() == "No expenses for December 2026."


def test_bad_month(tmp_path):
    result = run(tmp_path, "list", "--month", "2026-13")

    assert result.returncode == 1
    assert result.stderr.strip() == "Error: month must be YYYY-MM, e.g. 2026-12"
