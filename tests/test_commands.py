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
