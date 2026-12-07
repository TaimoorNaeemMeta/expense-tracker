# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project status

This repo currently holds only [SPEC.md](SPEC.md), the v1 specification for a command-line personal expense tracker. No code exists yet. SPEC.md is the source of truth: exact output strings, error messages and test cases are defined there and must match character-for-character. **Read SPEC.md before any task.**

The project is meant to be buildable by a beginner in one week (SPEC.md §8 has a day-by-day plan). Keep the code simple and readable at that level.

## Working with the user

The user is learning Python. After every change, explain what changed and why in simple words. Avoid jargon, or explain it when you can't.

## Constraints

- Python 3.10+, **standard library only** (`argparse`, `sqlite3`, `datetime`, `decimal`). `pytest` is the only allowed extra, and only for tests.
- Items in SPEC.md §7 (editing expenses, CSV, per-category budgets, colours, etc.) are out of scope for v1. Don't add them.

## Commands

```
python expenses.py <add|list|delete|summary|budget> [options]
python -m pytest                                  # all tests
python -m pytest tests/test_money.py              # one file
python -m pytest tests/test_money.py::test_name   # one test
```

Set `EXPENSES_DB=<path>` to use a database other than `expenses.db` (which sits next to `expenses.py`). Tests must always do this and must never touch the real `expenses.db`.

## Architecture (planned, SPEC.md §5)

- `money.py`: `parse_amount` (str → integer pence), `format_pence` (pence → `£1,204.00`), `percent_used`.
- `storage.py`: all sqlite3 code. Functions take the DB path or a connection as a parameter so tests can use `tmp_path`.
- `expenses.py`: argparse setup, one function per command, and **all** printing. `money.py` and `storage.py` return values and never print.
- `tests/`: `test_money.py`, `test_storage.py`, `test_commands.py`. The command tests run `expenses.py` via `subprocess.run` with `EXPENSES_DB` and `PYTHONIOENCODING=utf-8` set (helper shown in SPEC.md §6), so the `£` sign survives on Windows.

## Rules that are easy to get wrong

- **Money is integer pence.** Parse input with `decimal.Decimal`, never `float`. Expense amounts and the budget both go through the same `parse_amount` and produce the same error message.
- **Percentages round half up** (84.5% → 85%). Don't use built-in `round()`, which rounds half to even. Use `Decimal.quantize(..., ROUND_HALF_UP)` or `(spent*200 + budget) // (budget*2)`.
- Categories and payment methods are fixed lists, case-insensitive on input, stored lowercase.
- SQL always uses `?` placeholders.
- Every user-input error prints a single `Error: ...` line to **stderr**, exits with code 1, and never shows a traceback. Exact messages are in SPEC.md §4.
- The budget is one row in the `settings` table under the key `monthly_budget_pence`, and applies to every month.
- The database and tables are created automatically on first run (`CREATE TABLE IF NOT EXISTS`). Deleting `expenses.db` must leave the program working.
