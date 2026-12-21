import csv
import io
import re
from datetime import date

import pytest

from app.services.transaction_service import parse_filters


def record_count(response) -> int:
    """Page par '5 record(s)' wala number nikalta hai."""
    body = response.get_data(as_text=True)
    return int(re.search(r"(\d+) record\(s\)", body).group(1))


def csv_rows(response) -> list[list[str]]:
    text = response.get_data(as_text=True)
    assert text.startswith("\ufeff")  # UTF-8 BOM
    return list(csv.reader(io.StringIO(text.lstrip("\ufeff"))))


@pytest.fixture
def sample_data(add_transaction):
    """5 transactions, fixed dates (tests aaj ki date par depend nahi karte)."""
    add_transaction("Lunch", "250.50", "expense", "Food", date(2025, 3, 1))
    add_transaction("Salary", "50000", "income", "Salary", date(2025, 3, 2))
    add_transaction("50% discount shoes", "100", "expense", "Shopping", date(2025, 3, 3))
    add_transaction("Rent", "8000", "expense", "Bills", date(2025, 11, 5))
    add_transaction("Old Salary", "40000", "income", "Salary", date(2025, 11, 10))


# ---------- parse_filters (pure) ----------

def test_parse_filters_ignores_bad_values():
    filters = parse_filters(
        {"type": "hack", "category_id": "abc", "start_date": "garbage", "end_date": ""}
    )
    assert filters.type == ""
    assert filters.category_id is None
    assert filters.start_date is None
    assert filters.end_date is None
    assert filters.is_active is False


@pytest.mark.parametrize("value, expected", [("7", 7), ("-5", None), ("0", None), ("", None)])
def test_parse_filters_category_id(value, expected):
    assert parse_filters({"category_id": value}).category_id == expected


def test_parse_filters_swaps_reversed_dates():
    filters = parse_filters({"start_date": "2025-11-30", "end_date": "2025-11-01"})
    assert filters.start_date == date(2025, 11, 1)
    assert filters.end_date == date(2025, 11, 30)


def test_parse_filters_trims_and_limits_search_text():
    filters = parse_filters({"q": "  " + "a" * 150 + "  "})
    assert filters.q == "a" * 100


def test_to_query_args_contains_only_active_filters():
    filters = parse_filters({"q": "food", "type": "expense", "start_date": "2025-01-01"})
    assert filters.to_query_args() == {
        "q": "food",
        "type": "expense",
        "start_date": "2025-01-01",
    }


# ---------- list page ----------

def test_no_filters_shows_everything(client, sample_data):
    assert record_count(client.get("/transactions/")) == 5


def test_search_is_case_insensitive(client, sample_data):
    assert record_count(client.get("/transactions/", query_string={"q": "LUNCH"})) == 1


def test_percent_is_searched_literally(client, sample_data):
    assert record_count(client.get("/transactions/", query_string={"q": "%"})) == 1


def test_underscore_is_searched_literally(client, sample_data):
    response = client.get("/transactions/", query_string={"q": "_"})
    assert record_count(response) == 0
    assert "No transactions match your filters." in response.get_data(as_text=True)


def test_type_filter_and_totals(client, sample_data):
    response = client.get("/transactions/", query_string={"type": "income"})
    assert record_count(response) == 2
    assert "₹90,000.00" in response.get_data(as_text=True)


def test_category_filter(client, sample_data, category_id):
    response = client.get(
        "/transactions/", query_string={"category_id": category_id("Food", "expense")}
    )
    assert record_count(response) == 1


@pytest.mark.parametrize(
    "params, expected",
    [
        ({"start_date": "2025-11-01", "end_date": "2025-11-30"}, 2),
        ({"start_date": "2025-11-30", "end_date": "2025-11-01"}, 2),  # reversed
        ({"start_date": "2025-11-10", "end_date": "2025-11-10"}, 1),  # end inclusive
        ({"start_date": "2025-11-01"}, 2),
        ({"end_date": "2025-03-02"}, 2),
        ({"type": "expense", "start_date": "2025-11-01", "end_date": "2025-11-30"}, 1),
        ({"type": "hack"}, 5),
        ({"category_id": "abc"}, 5),
        ({"category_id": "9999"}, 0),
        ({"start_date": "garbage"}, 5),
    ],
)
def test_filter_combinations(client, sample_data, params, expected):
    assert record_count(client.get("/transactions/", query_string=params)) == expected


# ---------- CSV export ----------

def test_export_headers(client, sample_data):
    response = client.get("/transactions/export")
    assert response.status_code == 200
    assert response.mimetype == "text/csv"
    expected = f'attachment; filename="spendwise_transactions_{date.today().isoformat()}.csv"'
    assert response.headers["Content-Disposition"] == expected


def test_export_contains_all_rows_with_exact_amounts(client, sample_data):
    rows = csv_rows(client.get("/transactions/export"))
    assert rows[0] == ["Date", "Title", "Type", "Category", "Amount", "Description"]
    assert len(rows) == 6  # header + 5

    lunch = next(row for row in rows if row[1] == "Lunch")
    assert lunch == ["2025-03-01", "Lunch", "expense", "Food", "250.50", ""]


def test_export_respects_filters(client, sample_data):
    rows = csv_rows(client.get("/transactions/export", query_string={"type": "income"}))
    assert len(rows) == 3  # header + 2 income rows


def test_export_wildcard_search_is_literal(client, sample_data):
    assert len(csv_rows(client.get("/transactions/export", query_string={"q": "_"}))) == 1


def test_export_quotes_special_characters(client, add_transaction):
    add_transaction('Tea, "special"', "10", description="line one\nline two")

    rows = csv_rows(client.get("/transactions/export"))
    assert rows[1][1] == 'Tea, "special"'
    assert rows[1][5] == "line one\nline two"


@pytest.mark.parametrize("title", ["=1+1", "+cmd", "-cmd", "@cmd"])
def test_export_neutralizes_formula_injection(client, add_transaction, title):
    add_transaction(title, "10")
    rows = csv_rows(client.get("/transactions/export"))
    assert rows[1][1] == "'" + title