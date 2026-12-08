# CLAUDE.md

## Project status

[SPEC.md](SPEC.md) is the specification for a personal expense tracker. §1–9 cover **v1**, the command-line program (done). §10 covers **v2**, a FastAPI web API in `api.py` built on top of v1 (done). §11 covers **v3**: the data lives in PostgreSQL running in Docker instead of SQLite (done). §12 covers **v4**: a React + Vite + TypeScript web page in `frontend/` that uses the API. SPEC.md is the source of truth: exact output strings, error messages and test cases are defined there and must match character-for-character. **Read SPEC.md before any task.**

The project is meant to be buildable by a beginner in one week (SPEC.md §8 has a day-by-day plan). Keep the code simple and readable at that level.

## Working with the user

The user is learning Python. After every change, explain what changed and why in simple words. Avoid jargon, or explain it when you can't.

## Constraints

- Python 3.10+.
- `money.py` uses the **standard library only**. `expenses.py` uses the standard library plus `python-dotenv`; `storage.py` uses `psycopg` (v3).
- The only allowed extra packages are `psycopg[binary]` (PostgreSQL driver, `storage.py`), `python-dotenv` (reads `.env`), `fastapi` and `uvicorn` (for `api.py`, v2), `httpx` (for FastAPI's `TestClient` in tests), and `pytest` (tests only). Nothing else.
- In `frontend/`, the only allowed npm packages are `react`, `react-dom`, `vite`, `@vitejs/plugin-react`, `typescript`, `@types/react` and `@types/react-dom` (SPEC.md §12.1). Nothing else.
- `money.py` doesn't change for v3 or v4. All database code stays in `storage.py`; `get_db_path()` in `expenses.py` is the one place that decides which database is used (SPEC.md §11.1). For v4, `api.py` only gained CORS settings; endpoints and responses are unchanged.
- The frontend only talks to the API, sends amounts as strings, and never does money maths: it shows the API's `amount_display` / `total_display`.
- Items in SPEC.md §7 (editing expenses, CSV, per-category budgets, colours, etc.), §10.6 (except CORS) and §12.5 are out of scope. Don't add them.

## Virtual environment

Install the extra packages only inside a virtual environment in `.venv` (a private folder of packages for this project). It is listed in `.gitignore` and must never be committed.

```
python -m venv .venv
.venv\Scripts\activate              # Windows (macOS/Linux: source .venv/bin/activate)
pip install "psycopg[binary]" python-dotenv fastapi uvicorn httpx pytest
```

## Commands

The database must be running for the CLI, the API and the tests.

```
copy .env.example .env                            # once; .env is git-ignored and must never be committed
docker compose up -d                              # start PostgreSQL in Docker
docker compose down                               # stop it (data is kept; add -v to delete all data)
python expenses.py <add|list|delete|summary|budget> [options]
uvicorn api:app --reload                          # start the web API, docs at http://127.0.0.1:8000/docs
cd frontend; npm install                          # once (needs Node.js); node_modules is git-ignored
cd frontend; npm run dev                          # start the web page at http://localhost:5173 (API must be running)
cd frontend; npm run build                        # type-check and build the web page
python -m pytest                                  # all tests
python -m pytest tests/test_money.py              # one file
python -m pytest tests/test_money.py::test_name   # one test
python -m pytest tests/test_api.py                # web API tests
```

The program uses the database in `DATABASE_URL` (read from `.env`, unless already set in the environment). Tests use the `database_url` fixture in `tests/conftest.py`, which points at `TEST_DATABASE_URL` and empties it before each test. Tests must never touch the real `DATABASE_URL` database.

## Rules that are easy to get wrong

- Only `expenses.py` prints. `money.py` and `storage.py` return values and never print. `api.py` returns JSON and never prints.
- **Money is integer pence.** Parse input with `decimal.Decimal`, never `float`. Expense amounts and the budget both go through the same `parse_amount` and produce the same error message.
- **Percentages round half up** (84.5% → 85%). Don't use built-in `round()`, which rounds half to even. Use `Decimal.quantize(..., ROUND_HALF_UP)` or `(spent*200 + budget) // (budget*2)`.
- Categories and payment methods are fixed lists, case-insensitive on input, stored lowercase.
- SQL always uses `%s` placeholders (psycopg) with the values passed separately, never string formatting.
- Every user-input error prints a single `Error: ...` line to **stderr**, exits with code 1, and never shows a traceback. Exact messages are in SPEC.md §4.
- In the API, the same errors return `{"detail": "<§4 message without the 'Error: ' prefix>"}` with status 400, or 404 for an unknown ID (SPEC.md §10.4). In requests, amounts are JSON strings (`"12.50"`), never numbers.
- The budget is one row in the `settings` table under the key `monthly_budget_pence`, and applies to every month.
- The database and tables are created automatically on first run (`CREATE TABLE IF NOT EXISTS`). An empty database (e.g. after `docker compose down -v`) must leave the program working.
