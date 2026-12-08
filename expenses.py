"""Command-line expense tracker. Run: python expenses.py <command> [options]

This is the only file that prints. It reads what the user typed, checks it,
asks storage.py to save or fetch data, and prints the result.
"""

import argparse
import os
import sys
from datetime import date, datetime

import storage
from money import format_pence, parse_amount

CATEGORIES = ["food", "transport", "housing", "bills", "fun", "health", "other"]
PAYMENT_METHODS = ["cash", "card", "bank"]
DATE_ERROR = "date must be YYYY-MM-DD, e.g. 2026-12-07"


def get_db_path():
    """Use EXPENSES_DB if it is set, otherwise expenses.db next to this file."""
    path = os.environ.get("EXPENSES_DB")
    if path:
        return path
    folder = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(folder, "expenses.db")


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


def cmd_list(args, db_path):
    expenses = storage.list_expenses(db_path)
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


def build_parser():
    parser = argparse.ArgumentParser(description="Track your personal expenses.")
    commands = parser.add_subparsers(dest="command", required=True)

    add = commands.add_parser("add", help="record a new expense")
    add.add_argument("amount", help="amount in pounds, e.g. 12.50")
    add.add_argument("category", help=f"one of: {', '.join(CATEGORIES)}")
    add.add_argument("--date", help="YYYY-MM-DD (default: today)")
    add.add_argument("--desc", default="", help="description")
    add.add_argument("--pay", default="card", help=f"one of: {', '.join(PAYMENT_METHODS)} (default: card)")
    add.set_defaults(func=cmd_add)

    list_cmd = commands.add_parser("list", help="show expenses")
    list_cmd.set_defaults(func=cmd_list)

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
