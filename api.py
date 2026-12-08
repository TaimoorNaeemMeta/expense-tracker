"""Web API for the expense tracker (SPEC.md section 10).

Start it with:  uvicorn api:app --reload
Then open http://127.0.0.1:8000/docs to try every endpoint.

This file never prints. It checks the request using the same functions as
the command-line program, asks storage.py for the data, and returns JSON.
money.py, storage.py and expenses.py are used exactly as they are.
The web page in frontend/ (v4) calls these endpoints from the browser.
"""

import datetime

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

import storage
from expenses import (
    get_db_path,
    month_name,
    parse_category,
    parse_date,
    parse_month,
    parse_payment,
)
from money import format_pence, parse_amount, percent_used

app = FastAPI(title="Expense Tracker")

# --- CORS: let the web page in frontend/ call this API (SPEC.md section 12) --
# A browser only lets a page talk to a different address (here, the page on
# port 5173 and the API on port 8000) if the API says that page is allowed.
# Only the Vite dev server's two addresses are allowed; every other site is not.

FRONTEND_ORIGINS = ["http://localhost:5173", "http://127.0.0.1:5173"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=FRONTEND_ORIGINS,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Content-Type"],
)


# --- What the request bodies look like -------------------------------------
# FastAPI checks these shapes for us. If a required field is missing, or
# amount is a number instead of a string, it answers 422 by itself.

class NewExpense(BaseModel):
    amount: str
    category: str
    date: str | None = None
    description: str = ""
    payment: str = "card"


class NewBudget(BaseModel):
    amount: str


# --- Error responses, so they show up on the /docs page -------------------
# FastAPI only knows about errors we tell it about. 422 (wrong shape) is
# listed automatically on every endpoint that takes input; 400 and 404 are
# ours, so we describe them here and attach them with responses=... below.

class ErrorMessage(BaseModel):
    detail: str


def error_response(description, example):
    return {
        "model": ErrorMessage,
        "description": description,
        "content": {"application/json": {"example": {"detail": example}}},
    }


AMOUNT_EXAMPLE = "amount must be a positive number with at most 2 decimals, e.g. 12.50"

ADD_ERRORS = {400: error_response(
    "Bad amount, category, payment method or date", AMOUNT_EXAMPLE)}
LIST_ERRORS = {400: error_response(
    "Bad month or category",
    "unknown category 'snacks'. Choose from: food, transport, housing, bills, fun, health, other")}
SUMMARY_ERRORS = {400: error_response("Bad month", "month must be YYYY-MM, e.g. 2026-12")}
DELETE_ERRORS = {404: error_response("No expense with this ID", "no expense with ID 7.")}
BUDGET_ERRORS = {400: error_response("Bad amount", AMOUNT_EXAMPLE)}


# --- Small helpers ---------------------------------------------------------

def bad_request(error):
    """Turn a ValueError from our validators into a 400 response."""
    return HTTPException(status_code=400, detail=str(error))


def expense_to_json(expense):
    """The dict from storage.py, plus the amount formatted for people."""
    return {
        "id": expense["id"],
        "date": expense["date"],
        "amount_pence": expense["amount_pence"],
        "amount_display": format_pence(expense["amount_pence"]),
        "category": expense["category"],
        "description": expense["description"],
        "payment": expense["payment"],
    }


def budget_to_json(pence):
    """The budget in pence and formatted, or both None if no budget is set."""
    if pence is None:
        return {"budget_pence": None, "budget_display": None}
    return {"budget_pence": pence, "budget_display": format_pence(pence)}


# --- Endpoints -------------------------------------------------------------

@app.post("/expenses", status_code=201, responses=ADD_ERRORS)
def add_expense(new: NewExpense):
    try:
        amount_pence = parse_amount(new.amount)
        category = parse_category(new.category)
        payment = parse_payment(new.payment)
        if new.date is None:
            expense_date = datetime.date.today().isoformat()
        else:
            expense_date = parse_date(new.date)
    except ValueError as error:
        raise bad_request(error)

    db_path = get_db_path()
    new_id = storage.add_expense(
        db_path, expense_date, amount_pence, category, new.description, payment
    )

    result = expense_to_json({
        "id": new_id,
        "date": expense_date,
        "amount_pence": amount_pence,
        "category": category,
        "description": new.description,
        "payment": payment,
    })

    # Same warning as the command line if this month is now over budget.
    result["warning"] = None
    budget = storage.get_budget(db_path)
    if budget is not None:
        month = expense_date[:7]
        spent = storage.month_total(db_path, month)
        if spent > budget:
            result["warning"] = (
                f"Warning: {month_name(month)} spending is {format_pence(spent)}, "
                f"over your {format_pence(budget)} budget by {format_pence(spent - budget)}."
            )
    return result


@app.get("/expenses", responses=LIST_ERRORS)
def list_expenses(month: str | None = None, category: str | None = None):
    try:
        if month is not None:
            month = parse_month(month)
        if category is not None:
            category = parse_category(category)
    except ValueError as error:
        raise bad_request(error)

    expenses = storage.list_expenses(get_db_path(), month, category)
    total = 0
    for expense in expenses:
        total += expense["amount_pence"]

    return {
        "expenses": [expense_to_json(expense) for expense in expenses],
        "count": len(expenses),
        "total_pence": total,
        "total_display": format_pence(total),
    }


@app.delete("/expenses/{expense_id}", responses=DELETE_ERRORS)
def delete_expense(expense_id: int):
    expense = storage.delete_expense(get_db_path(), expense_id)
    if expense is None:
        raise HTTPException(status_code=404, detail=f"no expense with ID {expense_id}.")
    return expense_to_json(expense)


@app.get("/summary", responses=SUMMARY_ERRORS)
def summary(month: str | None = None):
    if month is None:
        month = datetime.date.today().strftime("%Y-%m")
    else:
        try:
            month = parse_month(month)
        except ValueError as error:
            raise bad_request(error)

    db_path = get_db_path()
    categories = []
    for category, pence in storage.category_totals(db_path, month):
        categories.append({
            "category": category,
            "total_pence": pence,
            "total_display": format_pence(pence),
        })
    spent = storage.month_total(db_path, month)

    budget_block = None
    budget = storage.get_budget(db_path)
    if budget is not None:
        over_budget = spent > budget
        if over_budget:
            difference = spent - budget   # how much over
        else:
            difference = budget - spent   # how much is left
        budget_block = {
            "budget_pence": budget,
            "budget_display": format_pence(budget),
            "percent_used": percent_used(spent, budget),
            "over_budget": over_budget,
            "difference_pence": difference,
            "difference_display": format_pence(difference),
        }

    return {
        "month": month,
        "month_name": month_name(month),
        "categories": categories,
        "total_pence": spent,
        "total_display": format_pence(spent),
        "budget": budget_block,
    }


@app.get("/budget")
def show_budget():
    return budget_to_json(storage.get_budget(get_db_path()))


@app.put("/budget", responses=BUDGET_ERRORS)
def set_budget(new: NewBudget):
    try:
        pence = parse_amount(new.amount)
    except ValueError as error:
        raise bad_request(error)
    storage.set_budget(get_db_path(), pence)
    return budget_to_json(pence)
