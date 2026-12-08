"""Command-line expense tracker. Run: python expenses.py <command> [options]

This is the only file that prints. It reads what the user typed, checks it,
asks storage.py to save or fetch data, and prints the result.
"""

import argparse
import os
import sys
from datetime import date, datetime

from dotenv import load_dotenv

import storage
from money import format_pence, parse_amount, percent_used

# Copy the settings from the .env file next to this file into os.environ.
# Anything already set (for example by the tests) is kept as it is.
load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"))

CATEGORIES = ["food", "transport", "housing", "bills", "fun", "health", "other"]
PAYMENT_METHODS = ["cash", "card", "bank"]
DATE_ERROR = "date must be YYYY-MM-DD, e.g. 2026-12-07"
MONTH_ERROR = "month must be YYYY-MM, e.g. 2026-12"


def get_db_path():
    """Return the database URL from DATABASE_URL (usually set in .env)."""
    url = os.environ.get("DATABASE_URL")
    if not url:
        raise ValueError("DATABASE_URL is not set. Copy .env.example to .env.")
    return url


def parse_category(text):
    category = text.lower()
    if category not in CATEGORIES:
        raise ValueError(
            f"unknown category '{text}'. Choose from: {', '.join(CATEGORIES)}"
        )
    return category


def parse_payment(text):
    payment = text.lower()
    if payment not in PAYMENT_METHODS:
        raise ValueError(
            f"unknown payment method '{text}'. Choose from: {', '.join(PAYMENT_METHODS)}"
        )
    return payment


def parse_date(text):
    """Accept only 'YYYY-MM-DD' that is a real date (no 2026-02-30)."""
    try:
        parsed = datetime.strptime(text, "%Y-%m-%d").date()
    except ValueError:
        raise ValueError(DATE_ERROR)
    # strptime also accepts '2026-1-5'; insist on the full two-digit form.
    if parsed.isoformat() != text:
        raise ValueError(DATE_ERROR)
    return text


def parse_month(text):
    """Accept only 'YYYY-MM' with a real month (01 to 12)."""
    try:
        parsed = datetime.strptime(text, "%Y-%m")
    except ValueError:
        raise ValueError(MONTH_ERROR)
    # strptime also accepts '2026-1'; insist on the full two-digit form.
    if parsed.strftime("%Y-%m") != text:
        raise ValueError(MONTH_ERROR)
    return text


def month_name(month):
    """Turn '2026-12' into 'December 2026'."""
    return datetime.strptime(month, "%Y-%m").strftime("%B %Y")


def cmd_add(args, db_path):
    amount_pence = parse_amount(args.amount)
    category = parse_category(args.category)
    payment = parse_payment(args.pay)
    if args.date is None:
        expense_date = date.today().isoformat()
    else:
        expense_date = parse_date(args.date)
    description = args.desc

    new_id = storage.add_expense(
        db_path, expense_date, amount_pence, category, description, payment
    )

    message = (
        f"Added expense #{new_id}: {format_pence(amount_pence)} {category} "
        f"({payment}) on {expense_date}"
    )
    if description:
        message += f', "{description}"'
    print(message)

    # Warn if this expense pushed its month over the budget.
    budget = storage.get_budget(db_path)
    if budget is not None:
        month = expense_date[:7]
        spent = storage.month_total(db_path, month)
        if spent > budget:
            print(
                f"Warning: {month_name(month)} spending is {format_pence(spent)}, "
                f"over your {format_pence(budget)} budget by {format_pence(spent - budget)}."
            )


def cmd_list(args, db_path):
    month = None
    if args.month is not None:
        month = parse_month(args.month)
    category = None
    if args.category is not None:
        category = parse_category(args.category)

    expenses = storage.list_expenses(db_path, month, category)
    if not expenses:
        print("No expenses found.")
        return

    print(f"{'ID':>3}  {'Date':<10}  {'Category':<9}  {'Payment':<7}{'Amount':>9}  Description")
    total = 0
    for expense in expenses:
        line = (
            f"{expense['id']:>3}  {expense['date']:<10}  {expense['category']:<9}  "
            f"{expense['payment']:<7}{format_pence(expense['amount_pence']):>9}  "
            f"{expense['description']}"
        )
        print(line.rstrip())
        total += expense["amount_pence"]

    count = len(expenses)
    word = "expense" if count == 1 else "expenses"
    print(f"{count} {word}, total {format_pence(total)}")


def cmd_delete(args, db_path):
    expense = storage.delete_expense(db_path, args.id)
    if expense is None:
        raise ValueError(f"no expense with ID {args.id}.")
    print(
        f"Deleted expense #{expense['id']}: {format_pence(expense['amount_pence'])} "
        f"{expense['category']} on {expense['date']}"
    )


def cmd_summary(args, db_path):
    if args.month is None:
        month = date.today().strftime("%Y-%m")
    else:
        month = parse_month(args.month)

    totals = storage.category_totals(db_path, month)
    if not totals:
        print(f"No expenses for {month_name(month)}.")
        return

    print(f"Summary for {month_name(month)}")
    for category, pence in totals:
        print(f"  {category:<9}{format_pence(pence):>10}")
    print("  " + "-" * 22)
    spent = storage.month_total(db_path, month)
    print(f"  {'Total':<9}{format_pence(spent):>10}")

    budget = storage.get_budget(db_path)
    if budget is None:
        print("No budget set. Use 'budget AMOUNT' to set one.")
        return
    percent = percent_used(spent, budget)
    if spent > budget:
        status = f"OVER by {format_pence(spent - budget)}"
    else:
        status = f"{format_pence(budget - spent)} left"
    print(f"Budget: {format_pence(budget)} — {status} ({percent}% used)")


def cmd_budget(args, db_path):
    if args.amount is None:
        budget = storage.get_budget(db_path)
        if budget is None:
            print("No budget set.")
        else:
            print(f"Monthly budget: {format_pence(budget)}")
        return

    budget = parse_amount(args.amount)
    storage.set_budget(db_path, budget)
    print(f"Monthly budget set to {format_pence(budget)}.")


class Parser(argparse.ArgumentParser):
    """Like argparse's parser, but its errors follow SPEC.md section 4:
    one 'Error: ...' line on stderr and exit code 1 (argparse uses 2)."""

    def error(self, message):
        print(f"Error: {message}", file=sys.stderr)
        sys.exit(1)


def build_parser():
    parser = Parser(description="Track your personal expenses.")
    commands = parser.add_subparsers(dest="command", required=True)

    add = commands.add_parser("add", help="record a new expense")
    add.add_argument("amount", help="amount in pounds, e.g. 12.50")
    add.add_argument("category", help=f"one of: {', '.join(CATEGORIES)}")
    add.add_argument("--date", help="YYYY-MM-DD (default: today)")
    add.add_argument("--desc", default="", help="description")
    add.add_argument("--pay", default="card", help=f"one of: {', '.join(PAYMENT_METHODS)} (default: card)")
    add.set_defaults(func=cmd_add)

    list_cmd = commands.add_parser("list", help="show expenses")
    list_cmd.add_argument("--month", help="only this month, YYYY-MM")
    list_cmd.add_argument("--category", help="only this category")
    list_cmd.set_defaults(func=cmd_list)

    delete = commands.add_parser("delete", help="remove an expense by its ID")
    delete.add_argument("id", type=int, help="the expense ID shown by 'list'")
    delete.set_defaults(func=cmd_delete)

    summary = commands.add_parser("summary", help="totals for a month by category")
    summary.add_argument("--month", help="YYYY-MM (default: this month)")
    summary.set_defaults(func=cmd_summary)

    budget = commands.add_parser("budget", help="set or show the monthly budget")
    budget.add_argument("amount", nargs="?", help="new budget in pounds, e.g. 1000 (leave out to show it)")
    budget.set_defaults(func=cmd_budget)

    return parser


def main():
    args = build_parser().parse_args()
    try:
        args.func(args, get_db_path())
    except ValueError as error:
        print(f"Error: {error}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
