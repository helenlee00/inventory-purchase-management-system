from collections.abc import Callable
from datetime import date, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient

ISSUES = "/api/v1/stock-issues"


@pytest.fixture
def staff(make_user: Callable, login: Callable) -> dict[str, str]:
    make_user("wh", role="WH")
    return login("wh")


@pytest.fixture
def manager(make_user: Callable, login: Callable) -> dict[str, str]:
    make_user("mgr", role="MGR")
    return login("mgr")


@pytest.fixture
def products(api: TestClient, staff: dict[str, str], manager: dict[str, str]) -> dict[str, int]:
    """Two products with stock: 24 COCA and 12 PEPSI, put in by a confirmed receipt."""
    supplier = api.post("/api/v1/suppliers", headers=manager, json={"name": "ABC Trading"})
    category = api.post("/api/v1/categories", headers=manager, json={"name": "Beverages"})
    ids = {}
    for sku in ("COCA", "PEPSI"):
        product = api.post(
            "/api/v1/products",
            headers=manager,
            json={
                "sku": sku,
                "name": sku.title(),
                "category_id": category.json()["id"],
                "base_unit": "can",
            },
        )
        ids[sku] = product.json()["id"]

    receipt = api.post(
        "/api/v1/goods-receipts",
        headers=staff,
        json={
            "supplier_id": supplier.json()["id"],
            "lines": [
                {"product_id": ids["COCA"], "quantity": 24, "unit_price": 8500},
                {"product_id": ids["PEPSI"], "quantity": 12, "unit_price": 8000},
            ],
        },
    )
    api.post(f"/api/v1/goods-receipts/{receipt.json()['id']}/confirm", headers=staff)
    return ids


@pytest.fixture
def new_sale(products: dict[str, int]) -> dict[str, Any]:
    return {
        "issue_type": "SALE",
        "note": "Morning sales",
        "lines": [
            {"product_id": products["COCA"], "quantity": 10, "selling_price": 10000},
            {"product_id": products["PEPSI"], "quantity": 2},  # price is optional
        ],
    }


@pytest.fixture
def draft(api: TestClient, staff: dict[str, str], new_sale: dict[str, Any]) -> dict[str, Any]:
    response = api.post(ISSUES, headers=staff, json=new_sale)
    assert response.status_code == 201, response.text
    return response.json()


def _stock(api: TestClient, headers: dict[str, str], product_id: int) -> float:
    return api.get(f"/api/v1/inventory/{product_id}", headers=headers).json()["quantity"]


# --- create -----------------------------------------------------------------------------


def test_create_saves_a_draft_without_changing_stock(
    api: TestClient, staff: dict[str, str], draft: dict[str, Any], products: dict[str, int]
) -> None:
    assert draft["status"] == "DRAFT"
    assert draft["code"] == f"SI-{draft['id']:06d}"
    assert draft["issue_type"] == "SALE"
    assert draft["reason"] is None  # not needed for a sale
    assert draft["issue_date"] == date.today().isoformat()
    assert draft["total_quantity"] == 12
    assert [(line["sku"], line["selling_price"]) for line in draft["lines"]] == [
        ("COCA", 10000),
        ("PEPSI", None),
    ]
    assert _stock(api, staff, products["COCA"]) == 24  # a draft never touches stock


@pytest.mark.parametrize(
    ("change", "field"),
    [
        ({"lines": []}, "lines"),
        ({"issue_type": "GIFT"}, "issue_type"),
        ({"lines": [{"product_id": 1, "quantity": 0}]}, "lines.0.quantity"),
        (
            {"lines": [{"product_id": 1, "quantity": 1, "selling_price": -1}]},
            "lines.0.selling_price",
        ),
    ],
)
def test_invalid_issue_is_rejected(
    api: TestClient,
    staff: dict[str, str],
    new_sale: dict[str, Any],
    change: dict[str, Any],
    field: str,
) -> None:
    response = api.post(ISSUES, headers=staff, json={**new_sale, **change})

    assert response.status_code == 422
    assert response.json()["error"]["details"][0]["field"] == field


@pytest.mark.parametrize("issue_type", ["DAMAGED_EXPIRED", "INTERNAL_USE", "OTHER"])
@pytest.mark.parametrize("reason", [None, "", "   "])
def test_non_sale_needs_a_reason(
    api: TestClient,
    staff: dict[str, str],
    products: dict[str, int],
    issue_type: str,
    reason: str | None,
) -> None:
    """BR-05."""
    body = {
        "issue_type": issue_type,
        "reason": reason,
        "lines": [{"product_id": products["COCA"], "quantity": 1}],
    }

    response = api.post(ISSUES, headers=staff, json=body)

    assert response.status_code == 400
    assert response.json()["error"]["details"] == {"field": "reason"}


def test_damaged_issue_with_reason(
    api: TestClient, staff: dict[str, str], products: dict[str, int]
) -> None:
    body = {
        "issue_type": "DAMAGED_EXPIRED",
        "reason": "  Expired on 01/12  ",
        "lines": [{"product_id": products["COCA"], "quantity": 3}],
    }

    response = api.post(ISSUES, headers=staff, json=body)

    assert response.status_code == 201
    assert response.json()["reason"] == "Expired on 01/12"


def test_selling_price_only_for_sales(
    api: TestClient, staff: dict[str, str], products: dict[str, int]
) -> None:
    body = {
        "issue_type": "INTERNAL_USE",
        "reason": "Shop cleaning",
        "lines": [{"product_id": products["COCA"], "quantity": 1, "selling_price": 5000}],
    }

    response = api.post(ISSUES, headers=staff, json=body)

    assert response.status_code == 400
    assert response.json()["error"]["details"] == {"field": "lines.0.selling_price"}


def test_issue_date_cannot_be_in_the_future(
    api: TestClient, staff: dict[str, str], new_sale: dict[str, Any]
) -> None:
    tomorrow = (date.today() + timedelta(days=1)).isoformat()

    response = api.post(ISSUES, headers=staff, json={**new_sale, "issue_date": tomorrow})

    assert response.status_code == 400
    assert response.json()["error"]["details"] == {"field": "issue_date"}


def test_line_products_must_exist_be_active_and_not_repeat(
    api: TestClient,
    staff: dict[str, str],
    manager: dict[str, str],
    new_sale: dict[str, Any],
    products: dict[str, int],
) -> None:
    coca_line = new_sale["lines"][0]
    repeated = api.post(ISSUES, headers=staff, json={**new_sale, "lines": [coca_line, coca_line]})
    missing = api.post(
        ISSUES,
        headers=staff,
        json={**new_sale, "lines": [coca_line, {**coca_line, "product_id": 999}]},
    )
    api.post(f"/api/v1/products/{products['PEPSI']}/deactivate", headers=manager)
    inactive = api.post(ISSUES, headers=staff, json=new_sale)

    for response in (repeated, missing, inactive):
        assert response.status_code == 400
        assert response.json()["error"]["details"] == {"field": "lines.1.product_id"}


# --- confirm ----------------------------------------------------------------------------


def test_confirm_takes_stock_out_and_records_movements(
    api: TestClient, staff: dict[str, str], draft: dict[str, Any], products: dict[str, int]
) -> None:
    response = api.post(f"{ISSUES}/{draft['id']}/confirm", headers=staff)

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "CONFIRMED"
    assert body["confirmed_by"] is not None and body["confirmed_at"] is not None
    assert _stock(api, staff, products["COCA"]) == 14
    assert _stock(api, staff, products["PEPSI"]) == 10

    movements = api.get(
        "/api/v1/inventory/movements", headers=staff, params={"movement_type": "ISSUE"}
    ).json()["items"]
    assert {(m["sku"], m["quantity_change"]) for m in movements} == {("COCA", -10), ("PEPSI", -2)}
    assert {(m["document_id"], m["note"]) for m in movements} == {(draft["id"], draft["code"])}


def test_cannot_issue_more_than_in_stock(
    api: TestClient, staff: dict[str, str], new_sale: dict[str, Any], products: dict[str, int]
) -> None:
    """BR-03: checked at confirmation, and the other lines are not taken out either
    (NFR-020)."""
    lines = [new_sale["lines"][0], {"product_id": products["PEPSI"], "quantity": 13}]
    issue = api.post(ISSUES, headers=staff, json={**new_sale, "lines": lines}).json()

    response = api.post(f"{ISSUES}/{issue['id']}/confirm", headers=staff)

    assert response.status_code == 409
    error = response.json()["error"]
    assert error["code"] == "INSUFFICIENT_STOCK"
    assert error["message"] == "Not enough stock for PEPSI: 12 available, 13 requested"
    assert error["details"]["field"] == "lines.1.quantity"
    assert api.get(f"{ISSUES}/{issue['id']}", headers=staff).json()["status"] == "DRAFT"
    assert _stock(api, staff, products["COCA"]) == 24


def test_stock_is_checked_when_confirming_not_when_saving(
    api: TestClient, staff: dict[str, str], new_sale: dict[str, Any], products: dict[str, int]
) -> None:
    """Two drafts can each ask for most of the stock; only the first confirm succeeds."""
    coca_20 = {**new_sale, "lines": [{"product_id": products["COCA"], "quantity": 20}]}
    first = api.post(ISSUES, headers=staff, json=coca_20).json()
    second = api.post(ISSUES, headers=staff, json=coca_20).json()

    assert api.post(f"{ISSUES}/{first['id']}/confirm", headers=staff).status_code == 200
    assert api.post(f"{ISSUES}/{second['id']}/confirm", headers=staff).status_code == 409
    assert _stock(api, staff, products["COCA"]) == 4


def test_confirmed_issue_is_locked(
    api: TestClient, staff: dict[str, str], draft: dict[str, Any], products: dict[str, int]
) -> None:
    """BR-02: a confirmed issue cannot be edited, confirmed again or cancelled."""
    url = f"{ISSUES}/{draft['id']}"
    api.post(f"{url}/confirm", headers=staff)

    responses = [
        api.patch(url, headers=staff, json={"note": "changed"}),
        api.post(f"{url}/confirm", headers=staff),
        api.post(f"{url}/cancel", headers=staff),
    ]

    for response in responses:
        assert response.status_code == 409
        assert response.json()["error"]["code"] == "ISSUE_NOT_DRAFT"
    assert _stock(api, staff, products["COCA"]) == 14  # not taken out twice
    assert api.delete(url, headers=staff).status_code == 405


def test_confirm_rechecks_products(
    api: TestClient,
    staff: dict[str, str],
    manager: dict[str, str],
    draft: dict[str, Any],
    products: dict[str, int],
) -> None:
    api.post(f"/api/v1/products/{products['PEPSI']}/deactivate", headers=manager)

    response = api.post(f"{ISSUES}/{draft['id']}/confirm", headers=staff)

    assert response.status_code == 400
    assert response.json()["error"]["details"] == {"field": "lines.1.product_id"}
    assert _stock(api, staff, products["COCA"]) == 24


# --- edit and cancel a draft ------------------------------------------------------------


def test_edit_draft(
    api: TestClient, staff: dict[str, str], draft: dict[str, Any], products: dict[str, int]
) -> None:
    response = api.patch(
        f"{ISSUES}/{draft['id']}",
        headers=staff,
        json={
            "issue_type": "DAMAGED_EXPIRED",
            "reason": "Dented cans",
            "note": "",  # "" clears the note
            "lines": [{"product_id": products["PEPSI"], "quantity": 1}],
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert (body["issue_type"], body["reason"], body["note"]) == (
        "DAMAGED_EXPIRED",
        "Dented cans",
        None,
    )
    assert [(line["sku"], line["quantity"]) for line in body["lines"]] == [("PEPSI", 1)]


def test_edit_rechecks_type_rules(
    api: TestClient, staff: dict[str, str], draft: dict[str, Any]
) -> None:
    """Changing a sale to another type needs a reason, and its prices must go."""
    url = f"{ISSUES}/{draft['id']}"

    no_reason = api.patch(url, headers=staff, json={"issue_type": "OTHER"})
    with_prices = api.patch(url, headers=staff, json={"issue_type": "OTHER", "reason": "Gift"})

    assert no_reason.json()["error"]["details"] == {"field": "reason"}
    assert with_prices.json()["error"]["details"] == {"field": "lines.0.selling_price"}
    assert api.get(url, headers=staff).json()["issue_type"] == "SALE"  # nothing saved


def test_cancel_draft(
    api: TestClient, staff: dict[str, str], draft: dict[str, Any], products: dict[str, int]
) -> None:
    url = f"{ISSUES}/{draft['id']}"

    cancelled = api.post(f"{url}/cancel", headers=staff)
    confirm_after_cancel = api.post(f"{url}/confirm", headers=staff)

    assert cancelled.json()["status"] == "CANCELLED"
    assert confirm_after_cancel.status_code == 409
    assert _stock(api, staff, products["COCA"]) == 24


# --- read and permissions ---------------------------------------------------------------


def test_list_filters(
    api: TestClient, staff: dict[str, str], new_sale: dict[str, Any], products: dict[str, int]
) -> None:
    last_week = (date.today() - timedelta(days=7)).isoformat()
    old = api.post(
        ISSUES,
        headers=staff,
        json={
            "issue_type": "INTERNAL_USE",
            "reason": "Staff drinks",
            "issue_date": last_week,
            "lines": [{"product_id": products["COCA"], "quantity": 1}],
        },
    ).json()
    recent = api.post(ISSUES, headers=staff, json=new_sale).json()
    api.post(f"{ISSUES}/{recent['id']}/confirm", headers=staff)

    def ids(**params: Any) -> list[int]:
        body = api.get(ISSUES, headers=staff, params=params).json()
        return [issue["id"] for issue in body["items"]]

    assert ids() == [recent["id"], old["id"]]  # newest first
    assert ids(issue_type="SALE") == [recent["id"]]
    assert ids(product_id=products["PEPSI"]) == [recent["id"]]
    assert ids(status="DRAFT") == [old["id"]]
    assert ids(date_to=last_week) == [old["id"]]  # date_to includes that day
    assert ids(date_from=date.today().isoformat()) == [recent["id"]]


def test_manager_can_read_but_not_change(
    api: TestClient, manager: dict[str, str], draft: dict[str, Any], new_sale: dict[str, Any]
) -> None:
    assert api.get(ISSUES, headers=manager).json()["total"] == 1
    assert api.get(f"{ISSUES}/{draft['id']}", headers=manager).status_code == 200
    assert api.post(ISSUES, headers=manager, json=new_sale).status_code == 403
    assert api.post(f"{ISSUES}/{draft['id']}/confirm", headers=manager).status_code == 403


def test_admin_cannot_see_issues(api: TestClient, make_user: Callable, login: Callable) -> None:
    make_user("admin", role="ADM")

    assert api.get(ISSUES, headers=login("admin")).status_code == 403


def test_missing_issue_returns_404(api: TestClient, staff: dict[str, str]) -> None:
    assert api.get(f"{ISSUES}/999", headers=staff).status_code == 404
    assert api.post(f"{ISSUES}/999/confirm", headers=staff).status_code == 404
