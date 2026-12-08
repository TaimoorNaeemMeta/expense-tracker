"""Tests for the web API (SPEC.md section 10.5).

TestClient calls the API directly, without starting a real server.
Every test gets the emptied test database (see conftest.py), never the real one.
"""

import pytest
from fastapi.testclient import TestClient

from api import app

AMOUNT_ERROR = "amount must be a positive number with at most 2 decimals, e.g. 12.50"


@pytest.fixture
def client(database_url, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", database_url)
    return TestClient(app)


def test_add_then_list(client):
    response = client.post("/expenses", json={
        "amount": "12.50", "category": "food", "date": "2026-12-07",
        "description": "lunch", "payment": "cash",
    })
    assert response.status_code == 201
    added = response.json()
    assert added["id"] == 1
    assert added["amount_pence"] == 1250
    assert added["amount_display"] == "£12.50"
    assert added["warning"] is None

    response = client.get("/expenses")
    assert response.status_code == 200
    body = response.json()
    assert body["count"] == 1
    assert body["total_display"] == "£12.50"
    assert body["expenses"] == [{
        "id": 1, "date": "2026-12-07", "amount_pence": 1250,
        "amount_display": "£12.50", "category": "food",
        "description": "lunch", "payment": "cash",
    }]


def test_bad_amount(client):
    response = client.post("/expenses", json={"amount": "abc", "category": "food"})
    assert response.status_code == 400
    assert response.json() == {"detail": AMOUNT_ERROR}


def test_unknown_category(client):
    response = client.post("/expenses", json={"amount": "5", "category": "snacks"})
    assert response.status_code == 400
    assert response.json() == {
        "detail": "unknown category 'snacks'. Choose from: "
                  "food, transport, housing, bills, fun, health, other"
    }


def test_delete_unknown_id(client):
    response = client.delete("/expenses/99")
    assert response.status_code == 404
    assert response.json() == {"detail": "no expense with ID 99."}


def test_amount_as_number_is_rejected(client):
    response = client.post("/expenses", json={"amount": 12.5, "category": "food"})
    assert response.status_code == 422


def test_budget_unset_then_set(client):
    assert client.get("/budget").json() == {"budget_pence": None, "budget_display": None}

    response = client.put("/budget", json={"amount": "1000"})
    assert response.status_code == 200
    assert response.json() == {"budget_pence": 100000, "budget_display": "£1,000.00"}

    assert client.get("/budget").json()["budget_pence"] == 100000


def test_bad_budget_amount(client):
    response = client.put("/budget", json={"amount": "0"})
    assert response.status_code == 400
    assert response.json() == {"detail": AMOUNT_ERROR}


def test_summary_with_budget(client):
    client.post("/expenses", json={"amount": "800", "category": "housing", "date": "2026-12-01", "payment": "bank"})
    client.post("/expenses", json={"amount": "25", "category": "transport", "date": "2026-12-03"})
    client.post("/expenses", json={"amount": "12.50", "category": "food", "date": "2026-12-07", "payment": "cash"})
    client.put("/budget", json={"amount": "1000"})

    response = client.get("/summary", params={"month": "2026-12"})
    assert response.status_code == 200
    body = response.json()
    assert body["month_name"] == "December 2026"
    assert [c["category"] for c in body["categories"]] == ["housing", "transport", "food"]
    assert body["total_display"] == "£837.50"
    assert body["budget"] == {
        "budget_pence": 100000, "budget_display": "£1,000.00",
        "percent_used": 84, "over_budget": False,
        "difference_pence": 16250, "difference_display": "£162.50",
    }


def test_add_over_budget_gives_warning(client):
    client.put("/budget", json={"amount": "1000"})
    client.post("/expenses", json={"amount": "1000", "category": "housing", "date": "2026-12-01"})
    response = client.post("/expenses", json={"amount": "42.50", "category": "food", "date": "2026-12-07"})
    assert response.json()["warning"] == (
        "Warning: December 2026 spending is £1,042.50, "
        "over your £1,000.00 budget by £42.50."
    )


def test_docs_list_error_responses(client):
    """The /docs page is built from /openapi.json; check every error is in it."""
    paths = client.get("/openapi.json").json()["paths"]
    expected = {
        ("/expenses", "post"): {"400", "422"},
        ("/expenses", "get"): {"400", "422"},
        ("/expenses/{expense_id}", "delete"): {"404", "422"},
        ("/summary", "get"): {"400", "422"},
        ("/budget", "put"): {"400", "422"},
    }
    for (path, method), codes in expected.items():
        documented = set(paths[path][method]["responses"])
        assert codes <= documented, f"{method.upper()} {path} is missing {codes - documented}"


def test_cors_allows_frontend(client):
    """The browser asks first ("preflight") before the page may POST."""
    response = client.options("/expenses", headers={
        "Origin": "http://localhost:5173",
        "Access-Control-Request-Method": "POST",
        "Access-Control-Request-Headers": "Content-Type",
    })
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_cors_blocks_other_sites(client):
    response = client.get("/expenses", headers={"Origin": "http://evil.example"})
    assert "access-control-allow-origin" not in response.headers


def test_bad_month(client):
    response = client.get("/summary", params={"month": "2026-13"})
    assert response.status_code == 400
    assert response.json() == {"detail": "month must be YYYY-MM, e.g. 2026-12"}
