# Expense Tracker — Specification (v1)

A small command-line program for recording personal expenses, viewing them, and checking spending against a monthly budget.

**Target:** a beginner can build this in one week.
**Language:** Python 3.10 or newer (check with `python --version`).
**Dependencies:** standard library only (`argparse`, `sqlite3`, `datetime`, `decimal`). `pytest` is used for tests only.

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

### 2.5 Storage (SQLite)

The database file is `expenses.db`, created automatically in the same folder as `expenses.py` the first time the program runs.

If the environment variable `EXPENSES_DB` is set, its value is used as the database path instead. This exists so the tests in section 6 can point the program at a temporary database and never touch your real data.

```sql
CREATE TABLE IF NOT EXISTS expenses (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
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

Always use `?` placeholders in SQL queries; never build SQL with string formatting.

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
├── expenses.py      # argparse setup, one function per command, printing
├── storage.py       # all sqlite3 code: connect, create tables, add/list/delete/totals, budget get/set
├── money.py         # parse_amount("12.50") -> 1250, format_pence(1250) -> "£12.50", percent_used(...)
├── tests/
│   ├── test_money.py
│   ├── test_storage.py
│   └── test_commands.py
└── SPEC.md
```

Keep printing out of `storage.py` and `money.py`; they return values, and `expenses.py` decides what to print. This is what makes them easy to test.

`storage.py` functions should take the database path (or an open connection) as a parameter so tests can use a temporary database instead of the real `expenses.db`.

---

## 6. Tests (pytest)

Run with `python -m pytest`. Cover at least:

**money.py** (`tests/test_money.py`)
- `parse_amount`: `"12"` → 1200, `"12.5"` → 1250, `"12.50"` → 1250, `"0.01"` → 1
- `parse_amount` rejects `"0"`, `"-5"`, `"abc"`, `"1.234"`
- `format_pence`: 1250 → `"£12.50"`, 120400 → `"£1,204.00"`, 5 → `"£0.05"`
- `percent_used`: 83750 of 100000 → 84, 84500 of 100000 → 85, 104250 of 100000 → 104

**storage.py** (`tests/test_storage.py`, using pytest's `tmp_path` fixture for a fresh database)
- adding an expense then listing returns it with the right fields
- filtering by month and by category returns only matching rows
- deleting removes the row; deleting a missing ID reports failure
- month total and per-category totals are correct
- budget: unset returns `None`; set then get returns the value; setting again replaces it

**Commands** (`tests/test_commands.py`)

These tests run the real program the way a user would, and check what it prints. Each test runs `python expenses.py ...` with `subprocess.run`, with `EXPENSES_DB` set to a file inside `tmp_path`:

```python
import os, subprocess, sys

def run(tmp_path, *args):
    env = {**os.environ, "EXPENSES_DB": str(tmp_path / "test.db"), "PYTHONIOENCODING": "utf-8"}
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

Compare stderr after `.strip()` to ignore the trailing newline. None of these tests may create or change the real `expenses.db`.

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
| 3 | `expenses.py` with argparse and `EXPENSES_DB` support; working `add` and `list`; the add-then-list command test |
| 4 | `list` filters (`--month`, `--category`) and `delete` |
| 5 | `summary` with per-category totals |
| 6 | `budget` command, budget status in `summary`, warning after `add` |
| 7 | Error messages for every row in section 4, the three error command tests, try every example in this spec |

---

## 9. Done when

- Every example in section 3 produces the shown output (with your own data).
- Every bad input in section 4 prints the right `Error:` line, with no traceback.
- `python -m pytest` passes, including the command tests.
- Deleting `expenses.db` and running any command starts fresh without errors.
