# CLAUDE.md

## Project status

[SPEC.md](SPEC.md) is the specification for a personal expense tracker. §1–9 cover **v1**, the command-line program (done). §10 covers **v2**, a FastAPI web API in `api.py` built on top of v1. SPEC.md is the source of truth: exact output strings, error messages and test cases are defined there and must match character-for-character. **Read SPEC.md before any task.**

The project is meant to be buildable by a beginner in one week (SPEC.md §8 has a day-by-day plan). Keep the code simple and readable at that level.

## Working with the user

The user is learning Python. After every change, explain what changed and why in simple words. Avoid jargon, or explain it when you can't.

## Constraints

- Python 3.10+.
- The v1 files (`expenses.py`, `money.py`, `storage.py`) use the **standard library only** (`argparse`, `sqlite3`, `datetime`, `decimal`).
- The only allowed extra packages are `fastapi` and `uvicorn` (for `api.py`, v2), `httpx` (for FastAPI's `TestClient` in tests), and `pytest` (tests only). Nothing else.
- **`money.py` and `storage.py` must not change for v2.** `api.py` imports them, and the validators in `expenses.py`, as they are (SPEC.md §10.1).
- Items in SPEC.md §7 (editing expenses, CSV, per-category budgets, colours, etc.) and §10.6 are out of scope. Don't add them.

## Virtual environment

Install the extra packages only inside a virtual environment in `.venv` (a private folder of packages for this project). It is listed in `.gitignore` and must never be committed.

```
python -m venv .venv
.venv\Scripts\activate              # Windows (macOS/Linux: source .venv/bin/activate)
pip install fastapi uvicorn httpx pytest
```

## Commands

```
python expenses.py <add|list|delete|summary|budget> [options]
uvicorn api:app --reload                          # start the web API, docs at http://127.0.0.1:8000/docs
python -m pytest                                  # all tests
python -m pytest tests/test_money.py              # one file
python -m pytest tests/test_money.py::test_name   # one test
python -m pytest tests/test_api.py                # web API tests
```

Set `EXPENSES_DB=<path>` to use a database other than `expenses.db` (which sits next to `expenses.py`). Tests must always do this and must never touch the real `expenses.db`.

## Rules that are easy to get wrong

- Only `expenses.py` prints. `money.py` and `storage.py` return values and never print. `api.py` returns JSON and never prints.
- **Money is integer pence.** Parse input with `decimal.Decimal`, never `float`. Expense amounts and the budget both go through the same `parse_amount` and produce the same error message.
- **Percentages round half up** (84.5% → 85%). Don't use built-in `round()`, which rounds half to even. Use `Decimal.quantize(..., ROUND_HALF_UP)` or `(spent*200 + budget) // (budget*2)`.
- Categories and payment methods are fixed lists, case-insensitive on input, stored lowercase.
- SQL always uses `?` placeholders.
- Every user-input error prints a single `Error: ...` line to **stderr**, exits with code 1, and never shows a traceback. Exact messages are in SPEC.md §4.
- In the API, the same errors return `{"detail": "<§4 message without the 'Error: ' prefix>"}` with status 400, or 404 for an unknown ID (SPEC.md §10.4). In requests, amounts are JSON strings (`"12.50"`), never numbers.
- The budget is one row in the `settings` table under the key `monthly_budget_pence`, and applies to every month.
- The database and tables are created automatically on first run (`CREATE TABLE IF NOT EXISTS`). Deleting `expenses.db` must leave the program working.
