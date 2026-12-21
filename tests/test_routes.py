import calendar
from datetime import date

import pytest


@pytest.mark.parametrize(
    "url",
    [
        "/",
        "/?period=month",
        "/?period=garbage",
        "/transactions/",
        "/transactions/add",
        "/transactions/export",
        "/budgets/",
        "/budgets/?month=garbage",
        "/analytics/",
        "/analytics/data/monthly",
        "/analytics/data/categories",
        "/analytics/data/daily",
        "/db-check",
    ],
)
def test_pages_load(client, url):
    assert client.get(url).status_code == 200


def test_unknown_url_shows_custom_404(client):
    response = client.get("/no-such-page")
    assert response.status_code == 404
    assert "Page not found" in response.get_data(as_text=True)


def test_missing_transaction_edit_returns_404(client):
    assert client.get("/transactions/9999/edit").status_code == 404


def test_non_integer_id_returns_404(client):
    assert client.get("/transactions/abc/edit").status_code == 404


def test_delete_via_get_is_not_allowed(client):
    response = client.get("/transactions/1/delete")
    assert response.status_code == 405
    assert "Method not allowed" in response.get_data(as_text=True)
    assert "POST" in response.headers["Allow"]


def test_monthly_endpoint_clamps_months(client):
    assert len(client.get("/analytics/data/monthly").get_json()["labels"]) == 6
    assert len(client.get("/analytics/data/monthly?months=abc").get_json()["labels"]) == 6
    assert len(client.get("/analytics/data/monthly?months=100").get_json()["labels"]) == 12
    assert len(client.get("/analytics/data/monthly?months=0").get_json()["labels"]) == 1


def test_daily_endpoint_falls_back_to_current_month(client):
    today = date.today()
    expected_days = calendar.monthrange(today.year, today.month)[1]

    for bad_value in ("garbage", "2026-13", ""):
        data = client.get("/analytics/data/daily", query_string={"month": bad_value}).get_json()
        assert len(data["labels"]) == expected_days


def test_categories_endpoint_returns_numbers_not_strings(client, add_transaction):
    add_transaction("Shoes", "3000", "expense", "Shopping")
    data = client.get("/analytics/data/categories").get_json()
    assert data["labels"] == ["Shopping"]
    assert data["values"] == [3000.0]