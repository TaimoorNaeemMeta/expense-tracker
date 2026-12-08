# Expense Tracker — Specification (v1, v2, v3 and v4)

A small command-line program for recording personal expenses, viewing them, and checking spending against a monthly budget.

Sections 1–9 describe **v1**, the command-line program. Section 10 describes **v2**, a web API built on top of v1. Section 11 describes **v3**, which moves the data from SQLite to PostgreSQL running in Docker. Section 12 describes **v4**, a web page (React) that uses the v2 API. Where a later version changed an earlier section, that section has been updated to describe it.

**Target:** a beginner can build this in one week.
**Language:** Python 3.10 or newer (check with `python --version`).
**Dependencies:** standard library (`argparse`, `datetime`, `decimal`), plus `psycopg[binary]` (the PostgreSQL driver) and `python-dotenv` (reads the `.env` file) since v3. `pytest` is used for tests only. Docker runs the database.

---

## 1. Commands at a glance

The program is run as `python expenses.py <command> [options]`.

| Command | Purpose |
|---|---|
| `add` | Record a new expense |
| `list` | Show expenses, optionally filtered by month and/or category |
| `delete` | Remove an expense by its ID |
| `summary` | Show the total for a month, broken down by category, and compare it with the budget |
| `budget` | Set or show the monthly budget |

`python expenses.py --help` and `python expenses.py <command> --help` print usage (argparse gives you this for free).

---

## 2. Data

### 2.1 Expense fields

| Field | Required | Format | Default |
|---|---|---|---|
| id | auto | whole number, assigned by the database | — |
| amount | yes | positive number with at most 2 decimals, e.g. `12`, `12.5`, `12.50` | — |
| category | yes | one of the fixed categories (below) | — |
| date | no | `YYYY-MM-DD` | today |
| description | no | free text | empty |
| payment method | no | one of the fixed payment methods (below) | `card` |

### 2.2 Fixed lists

- **Categories:** `food`, `transport`, `housing`, `bills`, `fun`, `health`, `other`
- **Payment methods:** `cash`, `card`, `bank`

Input is case-insensitive (`Food` is accepted and stored as `food`). Any other value is rejected with an error that lists the valid choices.

### 2.3 Money

- Amounts are stored as **integer pence** (`12.50` is stored as `1250`) so totals are always exact.
- Parse user input with `decimal.Decimal`, never `float`.
- Amounts are always displayed in pounds with two decimals: `£12.50`, `£1,204.00`.
- The user types amounts without the `£` sign (`12.50`, not `£12.50`).
- **The same rules apply to every amount the user types**, whether it is an expense amount or a budget amount: positive, at most 2 decimals, parsed by the same `parse_amount` function, and rejected with the same error message.

### 2.4 Percentages

Percentages (shown in `summary`) are rounded to the **nearest whole number**, with halves rounded up: 83.75% → `84%`, 84.5% → `85%`, 104.25% → `104%`.

Note: Python's built-in `round()` rounds halves to the nearest *even* number (`round(84.5)` is `84`), so don't use it here. Use `Decimal(...).quantize(Decimal("1"), rounding=ROUND_HALF_UP)`, or whole-number maths: `(spent_pence * 200 + budget_pence) // (budget_pence * 2)`.

### 2.5 Storage (PostgreSQL)

The data lives in a PostgreSQL database running in Docker (section 11). The program finds it through the environment variable `DATABASE_URL`, for example `postgresql://expenses:expenses@localhost:5432/expenses`. `expenses.py` reads it from a `.env` file next to `expenses.py` (with `python-dotenv`), unless it is already set in the environment. If it is missing, every command fails with `Error: DATABASE_URL is not set. Copy .env.example to .env.`

The tests use a separate database, `TEST_DATABASE_URL`, so they never touch your real data (section 6).

The tables are created automatically the first time the program runs:

```sql
CREATE TABLE IF NOT EXISTS expenses (
    id           SERIAL  PRIMARY KEY,
    date         TEXT    NOT NULL,   -- 'YYYY-MM-DD'
    amount_pence INTEGER NOT NULL,   -- always > 0
    category     TEXT    NOT NULL,
    description  TEXT    NOT NULL DEFAULT '',
    payment      TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS settings (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
-- The budget is stored as one row: key = 'monthly_budget_pence'
```

Always use `%s` placeholders in SQL queries (psycopg's placeholder) and pass the values separately; never build SQL with string formatting.

---

## 3. Command details

### 3.1 `add`

```
python expenses.py add AMOUNT CATEGORY [--date YYYY-MM-DD] [--desc TEXT] [--pay METHOD]
```

Example:

```
$ python expenses.py add 12.50 food --desc "lunch with Sam" --pay cash
Added expense #7: £12.50 food (cash) on 2026-12-07, "lunch with Sam"
```

If a budget is set and this expense's month is now over budget, print a warning after the confirmation:

```
Warning: December 2026 spending is £1,042.50, over your £1,000.00 budget by £42.50.
```

### 3.2 `list`

```
python expenses.py list [--month YYYY-MM] [--category CATEGORY]
```

- With no options, lists **all** expenses.
- `--month` and `--category` can be combined.
- Sorted by date (oldest first), then by ID.
- Ends with a count and total line.

```
$ python expenses.py list --month 2026-12
 ID  Date        Category   Payment   Amount  Description
  5  2026-12-01  housing    bank     £800.00  rent
  6  2026-12-03  transport  card      £25.00  bus pass
  7  2026-12-07  food       cash      £12.50  lunch with Sam
3 expenses, total £837.50
```

If nothing matches, print `No expenses found.`

### 3.3 `delete`

```
python expenses.py delete ID
```

```
$ python expenses.py delete 7
Deleted expense #7: £12.50 food on 2026-12-07
```

If the ID doesn't exist: `Error: no expense with ID 7.` (exit code 1). No confirmation prompt.

### 3.4 `summary`

```
python expenses.py summary [--month YYYY-MM]
```

Defaults to the current month. Shows each category that has spending (largest first), the month total, and the budget status if a budget is set. The percentage is rounded as described in section 2.4.

```
$ python expenses.py summary --month 2026-12
Summary for December 2026
  housing     £800.00
  transport    £25.00
  food         £12.50
  ----------------------
  Total       £837.50
Budget: £1,000.00 — £162.50 left (84% used)
```

If over budget, the last line reads: `Budget: £1,000.00 — OVER by £42.50 (104% used)`.
If no budget is set: `No budget set. Use 'budget AMOUNT' to set one.`
If the month has no expenses: `No expenses for December 2026.`

### 3.5 `budget`

```
python expenses.py budget [AMOUNT]
```

- With an amount: sets the monthly budget (replaces any previous one). Prints `Monthly budget set to £1,000.00.`
- The amount follows the same rules as expense amounts (section 2.3): `budget 0`, `budget -50`, `budget abc` and `budget 10.999` are all rejected with the amount error from section 4.
- Without an amount: prints the current budget, or `No budget set.`
- One overall budget applies to every month.

---

## 4. Errors and validation

All errors print a single line starting with `Error:` to stderr and exit with code 1. The program must never show a Python traceback for bad user input.

| Bad input | Message |
|---|---|
| amount (in `add` or `budget`) not a number, zero, negative, or more than 2 decimals | `Error: amount must be a positive number with at most 2 decimals, e.g. 12.50` |
| unknown category | `Error: unknown category 'snacks'. Choose from: food, transport, housing, bills, fun, health, other` |
| unknown payment method | `Error: unknown payment method 'paypal'. Choose from: cash, card, bank` |
| bad date | `Error: date must be YYYY-MM-DD, e.g. 2026-12-07` |
| bad month | `Error: month must be YYYY-MM, e.g. 2026-12` |
| unknown ID for delete | `Error: no expense with ID 7.` |

Future dates are allowed.

---

## 5. Suggested file layout

```
expense-tracker/
├── expenses.py         # argparse setup, one function per command, printing
├── storage.py          # all database code: connect, create tables, add/list/delete/totals, budget get/set
├── money.py            # parse_amount("12.50") -> 1250, format_pence(1250) -> "£12.50", percent_used(...)
├── api.py              # v2 web API
├── docker-compose.yml  # v3: the postgres service
├── db/init.sql         # v3: creates the test database on first start
├── .env.example        # v3: copy to .env (never committed)
├── tests/
│   ├── conftest.py     # v3: the database_url fixture (test database, emptied per test)
│   ├── test_money.py
│   ├── test_storage.py
│   ├── test_commands.py
│   └── test_api.py
├── frontend/           # v4: the web page (React + Vite + TypeScript)
│   ├── package.json    # npm packages and the dev/build scripts
│   ├── package-lock.json
│   ├── vite.config.ts  # dev server on port 5173
│   ├── tsconfig.json
│   ├── index.html
│   └── src/
│       ├── main.tsx    # starts React
│       ├── App.tsx     # the one page: form, month picker, table, total
│       ├── App.css
│       └── api.ts      # every call to the web API
└── SPEC.md
```

Keep printing out of `storage.py` and `money.py`; they return values, and `expenses.py` decides what to print. This is what makes them easy to test.

`storage.py` functions take the database URL as their first parameter so tests can use the test database instead of the real one.

---

## 6. Tests (pytest)

Run with `python -m pytest`. Cover at least:

**money.py** (`tests/test_money.py`)
- `parse_amount`: `"12"` → 1200, `"12.5"` → 1250, `"12.50"` → 1250, `"0.01"` → 1
- `parse_amount` rejects `"0"`, `"-5"`, `"abc"`, `"1.234"`
- `format_pence`: 1250 → `"£12.50"`, 120400 → `"£1,204.00"`, 5 → `"£0.05"`
- `percent_used`: 83750 of 100000 → 84, 84500 of 100000 → 85, 104250 of 100000 → 104

**storage.py** (`tests/test_storage.py`, using the `database_url` fixture from `tests/conftest.py`, which gives each test the emptied test database with IDs starting at 1)
- adding an expense then listing returns it with the right fields
- filtering by month and by category returns only matching rows
- deleting removes the row; deleting a missing ID reports failure
- month total and per-category totals are correct
- budget: unset returns `None`; set then get returns the value; setting again replaces it

**Commands** (`tests/test_commands.py`)

These tests run the real program the way a user would, and check what it prints. Each test runs `python expenses.py ...` with `subprocess.run`, with `DATABASE_URL` set to the test database from the `database_url` fixture:

```python
import os, subprocess, sys

def run(database_url, *args):
    env = {**os.environ, "DATABASE_URL": database_url, "PYTHONIOENCODING": "utf-8"}
    return subprocess.run(
        [sys.executable, "expenses.py", *args],
        capture_output=True, text=True, encoding="utf-8", env=env,
    )
```

(`PYTHONIOENCODING` and `encoding="utf-8"` make sure the `£` sign survives the trip on Windows.)

Required tests:

1. **Add then list.** Run `add 12.50 food --date 2026-12-07 --desc "lunch" --pay cash`, then `list`. Check:
   - both exit with code 0
   - the `add` output contains `Added expense #1: £12.50 food (cash) on 2026-12-07`
   - the `list` output contains a row with `2026-12-07`, `food`, `cash`, `£12.50` and `lunch`
   - the `list` output ends with `1 expenses, total £12.50` (or `1 expense, ...` if you choose to handle the singular)
2. **Bad amount.** Run `add abc food`. Check the exit code is 1, stderr is `Error: amount must be a positive number with at most 2 decimals, e.g. 12.50`, and stderr does not contain `Traceback`.
3. **Unknown category.** Run `add 5 snacks`. Check the exit code is 1 and stderr is `Error: unknown category 'snacks'. Choose from: food, transport, housing, bills, fun, health, other`.
4. **Unknown ID.** Run `delete 99` on an empty database. Check the exit code is 1 and stderr is `Error: no expense with ID 99.`

Compare stderr after `.strip()` to ignore the trailing newline. None of these tests may touch the real database (`DATABASE_URL`).

---

## 7. Out of scope for v1

Not in this version (good ideas for later):

- Editing an expense (delete and re-add instead)
- Income tracking
- Per-category budgets
- Custom or user-defined categories
- Multiple currencies
- CSV import/export
- Charts, colours, or an interactive menu
- Multiple users

---

## 8. Suggested one-week plan

| Day | Goal |
|---|---|
| 1 | `money.py` with `parse_amount`, `format_pence` and `percent_used`, plus their tests |
| 2 | `storage.py`: create tables, add expense, list all expenses; storage tests |
| 3 | `expenses.py` with argparse and `DATABASE_URL` support (`get_db_path`); working `add` and `list`; the add-then-list command test |
| 4 | `list` filters (`--month`, `--category`) and `delete` |
| 5 | `summary` with per-category totals |
| 6 | `budget` command, budget status in `summary`, warning after `add` |
| 7 | Error messages for every row in section 4, the three error command tests, try every example in this spec |

---

## 9. Done when

- Every example in section 3 produces the shown output (with your own data).
- Every bad input in section 4 prints the right `Error:` line, with no traceback.
- `python -m pytest` passes, including the command tests.
- Running any command against an empty database (no tables yet) starts fresh without errors.

---

## 10. v2: Web API

v2 lets other programs, such as a website or a phone app, use the expense tracker over HTTP. It is a small web API built with **FastAPI**. Each v1 command becomes one URL (an "endpoint").

### 10.1 Rules

- **`money.py` and `storage.py` must not change** while building v2. v2 is built on top of them. `expenses.py` doesn't change either. (v3, section 11, later changes `storage.py` and `get_db_path`, but still not `api.py`.)
- All the API code goes in one new file, **`api.py`**, which creates the FastAPI app: `app = FastAPI()`.
- `api.py` reuses what v1 already has:
  - from `storage.py`: `add_expense`, `list_expenses`, `delete_expense`, `month_total`, `category_totals`, `get_budget`, `set_budget`
  - from `money.py`: `parse_amount`, `format_pence`, `percent_used`
  - from `expenses.py`: `parse_category`, `parse_payment`, `parse_date`, `parse_month`, `month_name`, `get_db_path`

  Importing from `expenses.py` is safe because it only runs `main()` under `if __name__ == "__main__":`. Reusing these functions keeps every error message exactly the same as in v1.
- The database rule is the same as v1 (section 2.5): `get_db_path()` decides which database to use (`DATABASE_URL` since v3). The command-line program and the API share the same data.
- `api.py` never prints. Every endpoint returns JSON.
- Start the server with:

  ```
  uvicorn api:app --reload
  ```

  Then open `http://127.0.0.1:8000/docs` in a browser to try every endpoint (FastAPI makes this page for you).

**Money in JSON**
- In requests, `amount` is a **JSON string**, for example `"12.50"`, not the number `12.50`. JSON numbers with decimals become Python `float`s, and section 2.3 forbids those. The string goes straight into `parse_amount`.
- In responses, every amount appears twice: as whole pence (`"amount_pence": 1250`, for programs) and formatted (`"amount_display": "£12.50"`, made by `format_pence`, for people).

**The expense object.** Several responses contain an expense. It always looks like this:

```json
{
  "id": 7,
  "date": "2026-12-07",
  "amount_pence": 1250,
  "amount_display": "£12.50",
  "category": "food",
  "description": "lunch with Sam",
  "payment": "cash"
}
```

This is the dict returned by `storage.py` plus `amount_display`.

### 10.2 Commands mapped to endpoints

| v1 command | Method and path | Success status |
|---|---|---|
| `add` | `POST /expenses` | `201 Created` |
| `list` | `GET /expenses` (optional `?month=YYYY-MM&category=NAME`) | `200 OK` |
| `delete ID` | `DELETE /expenses/{id}` | `200 OK` |
| `summary` | `GET /summary` (optional `?month=YYYY-MM`, defaults to the current month) | `200 OK` |
| `budget` (show) | `GET /budget` | `200 OK` |
| `budget AMOUNT` (set) | `PUT /budget` | `200 OK` |

The examples below use the same data as section 3: expenses #5 (rent), #6 (bus pass) and #7 (lunch) in December 2026, and a £1,000.00 budget.

### 10.3 Endpoints

#### `POST /expenses`: add an expense

Request body. `amount` and `category` are required. `date` (default: today), `description` (default: `""`) and `payment` (default: `"card"`) are optional, just like in v1.

```json
{
  "amount": "12.50",
  "category": "food",
  "description": "lunch with Sam",
  "payment": "cash"
}
```

Response, `201 Created`: the new expense plus a `warning` field.

```json
{
  "id": 7,
  "date": "2026-12-07",
  "amount_pence": 1250,
  "amount_display": "£12.50",
  "category": "food",
  "description": "lunch with Sam",
  "payment": "cash",
  "warning": null
}
```

`warning` is `null`, unless a budget is set and this expense's month is now over it. In that case it holds the same text as the v1 warning (section 3.1):

```json
"warning": "Warning: December 2026 spending is £1,042.50, over your £1,000.00 budget by £42.50."
```

Category and payment are case-insensitive and stored lowercase, as in v1.

#### `GET /expenses`: list expenses

`GET /expenses?month=2026-12`. Both filters are optional and can be combined. Expenses are sorted by date (oldest first), then by ID.

Response, `200 OK`:

```json
{
  "expenses": [
    {"id": 5, "date": "2026-12-01", "amount_pence": 80000, "amount_display": "£800.00", "category": "housing", "description": "rent", "payment": "bank"},
    {"id": 6, "date": "2026-12-03", "amount_pence": 2500, "amount_display": "£25.00", "category": "transport", "description": "bus pass", "payment": "card"},
    {"id": 7, "date": "2026-12-07", "amount_pence": 1250, "amount_display": "£12.50", "category": "food", "description": "lunch with Sam", "payment": "cash"}
  ],
  "count": 3,
  "total_pence": 83750,
  "total_display": "£837.50"
}
```

If nothing matches, the response is still `200 OK`, with `"expenses": []`, `"count": 0`, `"total_pence": 0` and `"total_display": "£0.00"`. An empty list is not an error.

#### `DELETE /expenses/{id}`: delete an expense

`DELETE /expenses/7`. No request body.

Response, `200 OK`: the expense that was deleted.

```json
{
  "id": 7,
  "date": "2026-12-07",
  "amount_pence": 1250,
  "amount_display": "£12.50",
  "category": "food",
  "description": "lunch with Sam",
  "payment": "cash"
}
```

#### `GET /summary`: monthly summary

`GET /summary?month=2026-12`. Without `month`, the current month is used.

Response, `200 OK`:

```json
{
  "month": "2026-12",
  "month_name": "December 2026",
  "categories": [
    {"category": "housing", "total_pence": 80000, "total_display": "£800.00"},
    {"category": "transport", "total_pence": 2500, "total_display": "£25.00"},
    {"category": "food", "total_pence": 1250, "total_display": "£12.50"}
  ],
  "total_pence": 83750,
  "total_display": "£837.50",
  "budget": {
    "budget_pence": 100000,
    "budget_display": "£1,000.00",
    "percent_used": 84,
    "over_budget": false,
    "difference_pence": 16250,
    "difference_display": "£162.50"
  }
}
```

- `categories` comes from `category_totals`: only categories with spending, largest first.
- `percent_used` comes from `percent_used` in `money.py`, which rounds halves up (section 2.4).
- `difference` is the money **left** when `over_budget` is `false`, and the amount **over** when it is `true`. When over budget (spent £1,042.50 of £1,000.00): `"percent_used": 104`, `"over_budget": true`, `"difference_pence": 4250`, `"difference_display": "£42.50"`.
- If no budget is set, `"budget": null`.
- If the month has no expenses: `"categories": []`, `"total_pence": 0` and `"total_display": "£0.00"`. The budget block is still filled in if a budget is set (0% used, the whole budget left).

#### `GET /budget`: show the budget

Response, `200 OK`:

```json
{"budget_pence": 100000, "budget_display": "£1,000.00"}
```

If no budget is set: `{"budget_pence": null, "budget_display": null}`.

#### `PUT /budget`: set the budget

Request body. The amount follows the same rules as expense amounts (section 2.3) and goes through `parse_amount`.

```json
{"amount": "1000"}
```

Response, `200 OK`: the new budget, in the same shape as `GET /budget`.

```json
{"budget_pence": 100000, "budget_display": "£1,000.00"}
```

### 10.4 Errors and status codes

Errors use FastAPI's `HTTPException`. The response body is:

```json
{"detail": "unknown category 'snacks'. Choose from: food, transport, housing, bills, fun, health, other"}
```

The `detail` text is the message from section 4 **without the `Error: ` prefix**. That prefix is only for the command line. The rest must match section 4 character for character.

| Bad input (section 4) | Where it can happen | Status | `detail` |
|---|---|---|---|
| bad amount | `POST /expenses`, `PUT /budget` | `400 Bad Request` | `amount must be a positive number with at most 2 decimals, e.g. 12.50` |
| unknown category | `POST /expenses`, `GET /expenses?category=` | `400 Bad Request` | `unknown category 'snacks'. Choose from: food, transport, housing, bills, fun, health, other` |
| unknown payment method | `POST /expenses` | `400 Bad Request` | `unknown payment method 'paypal'. Choose from: cash, card, bank` |
| bad date | `POST /expenses` | `400 Bad Request` | `date must be YYYY-MM-DD, e.g. 2026-12-07` |
| bad month | `GET /expenses?month=`, `GET /summary?month=` | `400 Bad Request` | `month must be YYYY-MM, e.g. 2026-12` |
| unknown ID for delete | `DELETE /expenses/{id}` | `404 Not Found` | `no expense with ID 7.` |

**`422 Unprocessable Entity`** is not in section 4. FastAPI sends it automatically when a request has the wrong *shape*: a required field is missing, the JSON is broken, `amount` is sent as a number instead of a string, or `{id}` is not a whole number. Its body is FastAPI's own `{"detail": [ ... ]}` list. You don't need to write any code for this.

The server must never crash or show a traceback because of bad input.

### 10.5 Tests (`tests/test_api.py`)

Use FastAPI's `TestClient` (it needs `httpx` installed). It calls the API directly, without starting a server. Point `DATABASE_URL` at the test database (the `database_url` fixture) so the real database is never touched:

```python
import pytest
from fastapi.testclient import TestClient
from api import app

@pytest.fixture
def client(database_url, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", database_url)
    return TestClient(app)
```

Required tests:

1. **Add then list.** `POST /expenses` with `{"amount": "12.50", "category": "food", "date": "2026-12-07", "description": "lunch", "payment": "cash"}` returns `201`, `"id": 1` and `"amount_pence": 1250`. Then `GET /expenses` returns `200`, `"count": 1`, `"total_display": "£12.50"`, and the same expense.
2. **Bad amount.** `POST /expenses` with `{"amount": "abc", "category": "food"}` returns `400` and `{"detail": "amount must be a positive number with at most 2 decimals, e.g. 12.50"}`.
3. **Unknown category.** `POST /expenses` with `{"amount": "5", "category": "snacks"}` returns `400` and the unknown category `detail`.
4. **Unknown ID.** `DELETE /expenses/99` on an empty database returns `404` and `{"detail": "no expense with ID 99."}`.
5. **Amount as a number.** `POST /expenses` with `{"amount": 12.5, "category": "food"}` returns `422`.
6. **Budget.** `GET /budget` on an empty database returns both fields as `null`. `PUT /budget` with `{"amount": "1000"}` returns `"budget_pence": 100000`, and so does a following `GET /budget`.

All v1 tests must still pass.

### 10.6 Out of scope for v2

- Everything in section 7
- Logins, user accounts or API keys
- A web page or front end (later added in v4, section 12)
- CORS settings (later added in v4, section 12) and deployment to a real server

### 10.7 Done when

- Every endpoint in 10.3 gives the shown response (with your own data).
- Every bad input in 10.4 returns the listed status code and `detail`, with no crash.
- `git diff` shows no changes to `money.py`, `storage.py` or `expenses.py` (at the time v2 was built).
- `python -m pytest` passes, including `tests/test_api.py`.

---

## 11. v3: PostgreSQL in Docker

v3 moves the data from a SQLite file to a PostgreSQL database running in a Docker container. Everything the user sees stays the same: every command, endpoint, output line and error message in sections 1–10 is unchanged.

### 11.1 Rules

- **Only `storage.py` and `get_db_path()` in `expenses.py` change.** `api.py` and `money.py` don't change. (v4, section 12, later adds CORS settings to `api.py`.)
- `storage.py` uses `psycopg` (version 3) instead of `sqlite3`. Function names, arguments and return values stay the same; the first argument is now the database URL.
  - `id` is `SERIAL PRIMARY KEY`. A new ID comes back with `INSERT ... RETURNING id`.
  - Setting the budget uses `INSERT ... ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value`.
  - Placeholders are `%s`.
- `get_db_path()` returns `DATABASE_URL`, loaded from `.env` by `python-dotenv` (values already set in the environment win). If it is missing it raises `ValueError("DATABASE_URL is not set. Copy .env.example to .env.")`, which the CLI prints as one `Error:` line.
- Old data in `expenses.db` is not copied over.

### 11.2 Files

- **`docker-compose.yml`**: one service, `postgres` (image `postgres:17`).
  - Its user, password and database name come from `.env` (`POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`).
  - It publishes port `5432` and keeps the data in the named volume `pgdata`.
  - It has a `pg_isready` healthcheck.
  - It runs `db/init.sql` the first time the volume is created.
- **`db/init.sql`**: `CREATE DATABASE expenses_test;`, the tests' own database.
- **`.env.example`** (committed): a template. Copy it to **`.env`**, which is listed in `.gitignore` and never committed:

  ```
  POSTGRES_USER=expenses
  POSTGRES_PASSWORD=expenses
  POSTGRES_DB=expenses
  DATABASE_URL=postgresql://expenses:expenses@localhost:5432/expenses
  TEST_DATABASE_URL=postgresql://expenses:expenses@localhost:5432/expenses_test
  ```

- **`tests/conftest.py`**: the `database_url` fixture.
  - Reads `TEST_DATABASE_URL` with `dotenv_values` (which doesn't change `os.environ`). It refuses to run if that URL equals `DATABASE_URL`.
  - Makes sure the tables exist, then runs `TRUNCATE expenses, settings RESTART IDENTITY`, so every test starts empty with IDs from 1.
  - If the database can't be reached, the test fails with a message saying to run `docker compose up -d`.

### 11.3 Commands

```
copy .env.example .env      # once (macOS/Linux: cp .env.example .env)
docker compose up -d        # start the database in the background
docker compose ps           # check it is running ("healthy")
docker compose down         # stop it; the data is kept in the pgdata volume
docker compose down -v      # stop it AND delete all data (the next start is a fresh database)
```

The database must be running for the CLI, the API and the tests.

### 11.4 Done when

- `docker compose up -d` starts a healthy `postgres` container.
- Every example in sections 3 and 10.3 still gives the shown output.
- `python -m pytest` passes, and the tests never touch the `DATABASE_URL` database.
- `.env` is not tracked by git; `.env.example` is.

---

## 12. v4: Web frontend

v4 adds a web page, so expenses can be added, viewed and deleted in a browser. It is a small **React** app written in **TypeScript** and run with **Vite**, in the `frontend/` folder. The page only talks to the v2 web API (section 10); it never touches the database.

### 12.1 Rules

- **`money.py`, `storage.py` and `expenses.py` don't change.**
- **`api.py` only gains CORS settings.** A browser blocks a page from calling a different address (the page is on port 5173, the API on port 8000) unless the API says the page is allowed. `api.py` adds FastAPI's `CORSMiddleware` with exactly these allowed origins:

  ```python
  FRONTEND_ORIGINS = ["http://localhost:5173", "http://127.0.0.1:5173"]
  ```

  and allows the methods `GET`, `POST`, `PUT`, `DELETE` and the header `Content-Type`. Requests from any other site get no `access-control-allow-origin` header, so the browser blocks them. No endpoint, response or error message changes.
- The page calls the API at `http://127.0.0.1:8000` (the `API_URL` constant in `frontend/src/api.ts`). All API calls live in `api.ts`.
- The Vite dev server always uses port `5173` (`strictPort` in `vite.config.ts`), because that is the port in the CORS list.
- **The page never does money maths.** Amounts are sent as JSON strings (`"12.50"`), exactly as typed, and every amount shown comes from the API's `amount_display` / `total_display`. Checking the amount is the API's job (`parse_amount`).
- npm packages allowed: `react`, `react-dom` (the page); `vite`, `@vitejs/plugin-react`, `typescript`, `@types/react`, `@types/react-dom` (building only). Nothing else. `frontend/node_modules/` and `frontend/dist/` are in `.gitignore`; `package-lock.json` is committed.

### 12.2 The page

One page, with three parts:

1. **Add an expense** form: amount (text box), category (drop-down of the fixed categories, section 2.2), date (date picker, defaults to today), description (optional), payment (drop-down, defaults to `card`), and an **Add** button. It sends `POST /expenses`. On success the amount and description boxes are cleared and the table reloads. If the response's `warning` is not `null`, the warning text is shown under the form.
2. **Month picker** (defaults to the current month) and a **table** of that month's expenses from `GET /expenses?month=YYYY-MM`, with the columns Date, Category, Payment, Amount, Description, and a **Delete** button on each row. Delete sends `DELETE /expenses/{id}` with no confirmation (like the `delete` command) and reloads the table. If the month has no expenses, the page shows `No expenses found.`
3. **Month total** under the table: `Total for December 2026: £837.50`, using the list response's `total_display`.

**Errors.** When the API answers 400 or 404, the page shows its `detail` text in red, e.g. `unknown category 'snacks'. Choose from: food, transport, housing, bills, fun, health, other`. A 422 shows `Please check the form.` If the API can't be reached, the page shows `Can't reach the API. Is 'uvicorn api:app --reload' running?`

### 12.3 Commands

Node.js (LTS) must be installed (`node --version`). Once, to download the packages:

```
cd frontend
npm install
```

Then, with the database (section 11.3) and the API (section 10.1) running, in a second terminal:

```
cd frontend
npm run dev          # then open http://localhost:5173
npm run build        # type-checks the code (tsc) and builds it into frontend/dist
```

### 12.4 Tests

In `tests/test_api.py`:

1. **CORS allows the page.** An `OPTIONS /expenses` request with the headers `Origin: http://localhost:5173`, `Access-Control-Request-Method: POST` and `Access-Control-Request-Headers: Content-Type` returns `200` and `access-control-allow-origin: http://localhost:5173`.
2. **CORS blocks other sites.** `GET /expenses` with `Origin: http://evil.example` has no `access-control-allow-origin` header.

For the frontend, `npm run build` must succeed with no TypeScript errors. All earlier tests must still pass.

### 12.5 Out of scope for v4

- Everything in sections 7 and 10.6 (except CORS, now added)
- Editing an expense, and screens for the budget or the category summary
- More than one page, routing, or extra npm packages (UI or styling libraries, state libraries)
- Frontend unit tests
- Deployment, or serving the built page from the API

### 12.6 Done when

- With the database, the API and `npm run dev` running, `http://localhost:5173` can add an expense, show it in the month's table, show the right total, and delete it.
- Bad input (e.g. amount `abc`) shows the API's error message on the page.
- `git diff` shows no changes to `money.py`, `storage.py` or `expenses.py`.
- `python -m pytest` passes, including the two CORS tests, and `npm run build` succeeds.
