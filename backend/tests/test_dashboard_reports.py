import csv
import io
from collections.abc import Callable
from datetime import date, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient

DASHBOARD = "/api/v1/dashboard/summary"
REPORTS = "/api/v1/reports"


@pytest.fixture
def staff(make_user: Callable, login: Callable) -> dict[str, str]:
    make_user("wh", role="WH")
    return login("wh")


@pytest.fixture
def manager(make_user: Callable, login: Callable) -> dict[str, str]:
    make_user("mgr", role="MGR")
    return login("mgr")


def _product(
    api: TestClient, manager: dict[str, str], category_id: int, sku: str, minimum: int
) -> int:
    response = api.post(
        "/api/v1/products",
        headers=manager,
        json={
            "sku": sku,
            "name": f"{sku.title()} Can",
            "category_id": category_id,
            "base_unit": "can",
            "minimum_stock": minimum,
        },
    )
    return response.json()["id"]


def _issue(
    api: TestClient, staff: dict[str, str], lines: dict[int, float], **fields: Any
) -> dict[str, Any]:
    body = {
        "issue_type": "SALE",
        **fields,
        "lines": [{"product_id": pid, "quantity": qty} for pid, qty in lines.items()],
    }
    issue = api.post("/api/v1/stock-issues", headers=staff, json=body).json()
    api.post(f"/api/v1/stock-issues/{issue['id']}/confirm", headers=staff)
    return issue


def _approved_issue(
    api: TestClient,
    staff: dict[str, str],
    manager: dict[str, str],
    attach_photo: Callable,
    lines: dict[int, float],
    **fields: Any,
) -> dict[str, Any]:
    """An issue that is not a sale: photo, submit, then the manager approves it."""
    body = {**fields, "lines": [{"product_id": pid, "quantity": q} for pid, q in lines.items()]}
    issue = api.post("/api/v1/stock-issues", headers=staff, json=body).json()
    attach_photo(issue["id"], staff)
    api.post(f"/api/v1/stock-issues/{issue['id']}/submit", headers=staff)
    api.post(f"/api/v1/stock-issues/{issue['id']}/approve", headers=manager)
    return issue


@pytest.fixture
def shop(
    api: TestClient, staff: dict[str, str], manager: dict[str, str], attach_photo: Callable
) -> dict[str, Any]:
    """COCA: 24 in, 5 sold today -> 19 (minimum 10, in stock)
    PEPSI: 12 in, 10 sold 8 days ago -> 2 (minimum 5, low stock)
    FANTA: never stocked (out of stock); SPRITE: inactive."""
    supplier = api.post("/api/v1/suppliers", headers=manager, json={"name": "ABC Trading"}).json()
    category = api.post("/api/v1/categories", headers=manager, json={"name": "Beverages"}).json()
    ids = {
        sku: _product(api, manager, category["id"], sku, minimum)
        for sku, minimum in (("COCA", 10), ("PEPSI", 5), ("FANTA", 1), ("SPRITE", 0))
    }
    api.post(f"/api/v1/products/{ids['SPRITE']}/deactivate", headers=manager)

    receipt = api.post(
        "/api/v1/goods-receipts",
        headers=staff,
        json={
            "supplier_id": supplier["id"],
            "lines": [
                {"product_id": ids["COCA"], "quantity": 24, "unit_price": 8500},
                {"product_id": ids["PEPSI"], "quantity": 12, "unit_price": 8000},
            ],
        },
    ).json()
    api.post(f"/api/v1/goods-receipts/{receipt['id']}/confirm", headers=staff)
    api.post(  # a draft receipt: counted on the dashboard, not in reports
        "/api/v1/goods-receipts",
        headers=staff,
        json={
            "supplier_id": supplier["id"],
            "lines": [{"product_id": ids["COCA"], "quantity": 1, "unit_price": 1}],
        },
    )

    eight_days_ago = (date.today() - timedelta(days=8)).isoformat()
    _issue(api, staff, {ids["PEPSI"]: 10}, issue_date=eight_days_ago)
    _issue(api, staff, {ids["COCA"]: 5})
    _approved_issue(  # not a sale
        api,
        staff,
        manager,
        attach_photo,
        {ids["COCA"]: 1},
        issue_type="INTERNAL_USE",
        reason="Staff",
    )
    return {**ids, "supplier": supplier["id"], "receipt": receipt, "category": category["id"]}


# --- dashboard --------------------------------------------------------------------------


def test_dashboard_summary(api: TestClient, staff: dict[str, str], shop: dict[str, Any]) -> None:
    response = api.get(DASHBOARD, headers=staff)

    assert response.status_code == 200
    body = response.json()
    assert body["active_products"] == 3  # SPRITE is inactive
    assert (body["low_stock_count"], body["out_of_stock_count"]) == (1, 1)
    assert body["today_sales_quantity"] == 5  # internal use is not a sale
    assert (body["draft_receipts"], body["draft_issues"]) == (1, 0)
    assert body["pending_approval_issues"] == 0
    assert body["counts_awaiting_adjustment"] == 0
    # Out of stock first, then low stock; inactive products never appear.
    assert [(item["sku"], item["stock_status"]) for item in body["stock_alerts"]] == [
        ("FANTA", "OUT_OF_STOCK"),
        ("PEPSI", "LOW_STOCK"),
    ]
    assert [receipt["code"] for receipt in body["recent_receipts"]] == [shop["receipt"]["code"]]
    assert [m["movement_type"] for m in body["recent_movements"]] == [
        "ISSUE",
        "ISSUE",
        "ISSUE",
        "RECEIPT",
        "RECEIPT",
    ]


def test_dashboard_counts_waiting_for_adjustment(
    api: TestClient, staff: dict[str, str], shop: dict[str, Any]
) -> None:
    for _ in range(2):  # COCA has 18: each count finds only 17
        count = api.post(
            "/api/v1/stock-counts", headers=staff, json={"product_ids": [shop["COCA"]]}
        ).json()
        api.patch(
            f"/api/v1/stock-counts/{count['id']}",
            headers=staff,
            json={"lines": [{"product_id": shop["COCA"], "counted_quantity": 17}]},
        )
        api.post(f"/api/v1/stock-counts/{count['id']}/complete", headers=staff)
    exact = api.post(
        "/api/v1/stock-counts", headers=staff, json={"product_ids": [shop["PEPSI"]]}
    ).json()
    api.patch(
        f"/api/v1/stock-counts/{exact['id']}",
        headers=staff,
        json={"lines": [{"product_id": shop["PEPSI"], "counted_quantity": 2}]},
    )
    api.post(f"/api/v1/stock-counts/{exact['id']}/complete", headers=staff)

    # Two counts with a difference; the exact one has nothing to adjust.
    assert api.get(DASHBOARD, headers=staff).json()["counts_awaiting_adjustment"] == 2


def test_dashboard_needs_inventory_view(
    api: TestClient, manager: dict[str, str], make_user: Callable, login: Callable
) -> None:
    make_user("admin", role="ADM")

    assert api.get(DASHBOARD, headers=manager).status_code == 200
    assert api.get(DASHBOARD, headers=login("admin")).status_code == 403


# --- reports ----------------------------------------------------------------------------


def test_inventory_report(api: TestClient, manager: dict[str, str], shop: dict[str, Any]) -> None:
    rows = api.get(f"{REPORTS}/inventory", headers=manager).json()

    assert [(row["sku"], row["quantity"], row["stock_status"]) for row in rows] == [
        ("COCA", 18, "IN_STOCK"),
        ("FANTA", 0, "OUT_OF_STOCK"),
        ("PEPSI", 2, "LOW_STOCK"),
        ("SPRITE", 0, "OUT_OF_STOCK"),  # inactive products are reported too
    ]
    assert rows[0]["category_name"] == "Beverages"
    low = api.get(f"{REPORTS}/inventory", headers=manager, params={"stock_status": "LOW_STOCK"})
    assert [row["sku"] for row in low.json()] == ["PEPSI"]


def test_movement_report(api: TestClient, manager: dict[str, str], shop: dict[str, Any]) -> None:
    rows = api.get(
        f"{REPORTS}/movements", headers=manager, params={"product_id": shop["COCA"]}
    ).json()

    assert [
        (row["movement_type"], row["quantity_in"], row["quantity_out"], row["balance_after"])
        for row in rows
    ] == [("ISSUE", 0, 1, 18), ("ISSUE", 0, 5, 19), ("RECEIPT", 24, 0, 24)]
    assert rows[2]["reference"] == shop["receipt"]["code"]
    assert rows[2]["created_by_name"] == "Wh"


def test_sales_report_by_day_and_month(
    api: TestClient, manager: dict[str, str], shop: dict[str, Any]
) -> None:
    today = date.today()
    eight_days_ago = today - timedelta(days=8)

    by_day = api.get(f"{REPORTS}/sales", headers=manager).json()
    by_month = api.get(f"{REPORTS}/sales", headers=manager, params={"group_by": "month"}).json()
    recent = api.get(
        f"{REPORTS}/sales", headers=manager, params={"date_from": today.isoformat()}
    ).json()

    assert [(row["period"], row["sku"], row["quantity"]) for row in by_day] == [
        (today.isoformat(), "COCA", 5),
        (eight_days_ago.isoformat(), "PEPSI", 10),
    ]
    assert {(row["period"], row["sku"]) for row in by_month} == {
        (today.strftime("%Y-%m"), "COCA"),
        (eight_days_ago.strftime("%Y-%m"), "PEPSI"),
    }
    assert [row["sku"] for row in recent] == ["COCA"]


def test_sales_report_adds_up_a_week(
    api: TestClient, staff: dict[str, str], manager: dict[str, str], shop: dict[str, Any]
) -> None:
    # Three weeks ago: the shop fixture sells Pepsi 8 days ago, which falls in
    # the week two weeks back when today is a Monday.
    monday = date.today() - timedelta(days=date.today().weekday() + 21)
    for day in (monday, monday + timedelta(days=3)):
        _issue(api, staff, {shop["COCA"]: 2}, issue_date=day.isoformat())

    rows = api.get(
        f"{REPORTS}/sales",
        headers=manager,
        params={
            "group_by": "week",
            "date_from": monday.isoformat(),
            "date_to": (monday + timedelta(days=6)).isoformat(),
        },
    ).json()

    assert rows == [
        {
            "period": monday.isoformat(),
            "sku": "COCA",
            "product_name": "Coca Can",
            "base_unit": "can",
            "quantity": 4,
        }
    ]


def test_goods_receipt_report(
    api: TestClient, manager: dict[str, str], shop: dict[str, Any]
) -> None:
    rows = api.get(
        f"{REPORTS}/goods-receipts", headers=manager, params={"supplier_id": shop["supplier"]}
    ).json()

    assert rows == [  # the draft receipt is not reported
        {
            "receipt_date": date.today().isoformat(),
            "code": shop["receipt"]["code"],
            "supplier_name": "ABC Trading",
            "line_count": 2,
            "total_quantity": 36,
            "total_amount": 24 * 8500 + 12 * 8000,
        }
    ]
    other = api.get(f"{REPORTS}/goods-receipts", headers=manager, params={"supplier_id": 999})
    assert other.json() == []


def test_csv_export(api: TestClient, manager: dict[str, str], shop: dict[str, Any]) -> None:
    response = api.get(f"{REPORTS}/inventory", headers=manager, params={"format": "csv"})

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert response.headers["content-disposition"].startswith(
        'attachment; filename="inventory-report-'
    )
    text = response.content.decode("utf-8")
    assert text.startswith("\ufeff")  # so Excel reads UTF-8
    rows = list(csv.reader(io.StringIO(text.removeprefix("\ufeff"))))
    assert rows[0] == [
        "sku",
        "name",
        "category_name",
        "base_unit",
        "product_status",
        "quantity",
        "minimum_stock",
        "stock_status",
    ]
    assert rows[1] == ["COCA", "Coca Can", "Beverages", "can", "ACTIVE", "18", "10", "IN_STOCK"]


@pytest.mark.parametrize("report", ["movements", "sales", "goods-receipts"])
def test_every_report_exports_csv(
    api: TestClient, manager: dict[str, str], shop: dict[str, Any], report: str
) -> None:
    response = api.get(f"{REPORTS}/{report}", headers=manager, params={"format": "csv"})

    assert response.status_code == 200
    lines = response.content.decode("utf-8").splitlines()
    assert len(lines) > 1  # header + rows


def test_reports_are_for_managers(
    api: TestClient, staff: dict[str, str], make_user: Callable, login: Callable
) -> None:
    make_user("admin", role="ADM")

    for headers in (staff, login("admin")):
        assert api.get(f"{REPORTS}/inventory", headers=headers).status_code == 403


def test_unknown_format_is_rejected(api: TestClient, manager: dict[str, str]) -> None:
    response = api.get(f"{REPORTS}/inventory", headers=manager, params={"format": "xlsx"})

    assert response.status_code == 422
    assert response.json()["error"]["details"][0]["field"] == "format"
