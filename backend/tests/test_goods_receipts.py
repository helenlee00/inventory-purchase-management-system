from collections.abc import Callable
from datetime import date, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient

RECEIPTS = "/api/v1/goods-receipts"


@pytest.fixture
def staff(make_user: Callable, login: Callable) -> dict[str, str]:
    make_user("wh", role="WH")
    return login("wh")


@pytest.fixture
def manager(make_user: Callable, login: Callable) -> dict[str, str]:
    make_user("mgr", role="MGR")
    return login("mgr")


@pytest.fixture
def master_data(api: TestClient, manager: dict[str, str]) -> dict[str, int]:
    """One supplier and two products, created by the manager."""
    supplier = api.post("/api/v1/suppliers", headers=manager, json={"name": "ABC Trading"})
    category = api.post("/api/v1/categories", headers=manager, json={"name": "Beverages"})
    ids = {"supplier": supplier.json()["id"]}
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
    return ids


@pytest.fixture
def new_receipt(master_data: dict[str, int]) -> dict[str, Any]:
    return {
        "supplier_id": master_data["supplier"],
        "note": "Morning delivery",
        "lines": [
            {"product_id": master_data["COCA"], "quantity": 24, "unit_price": 8500},
            {
                "product_id": master_data["PEPSI"],
                "quantity": 12,
                "unit_price": 8000,
                "note": "2 cans dented",
            },
        ],
    }


@pytest.fixture
def draft(api: TestClient, staff: dict[str, str], new_receipt: dict[str, Any]) -> dict[str, Any]:
    response = api.post(RECEIPTS, headers=staff, json=new_receipt)
    assert response.status_code == 201, response.text
    return response.json()


def _stock(api: TestClient, headers: dict[str, str], product_id: int) -> float:
    return api.get(f"/api/v1/inventory/{product_id}", headers=headers).json()["quantity"]


# --- create -----------------------------------------------------------------------------


def test_create_saves_a_draft_without_changing_stock(
    api: TestClient, staff: dict[str, str], draft: dict[str, Any], master_data: dict[str, int]
) -> None:
    assert draft["status"] == "DRAFT"
    assert draft["code"] == f"GR-{draft['id']:06d}"
    assert draft["supplier_name"] == "ABC Trading"
    assert draft["receipt_date"] == date.today().isoformat()
    assert draft["total_amount"] == 24 * 8500 + 12 * 8000
    assert [(line["sku"], line["line_total"]) for line in draft["lines"]] == [
        ("COCA", 204000),
        ("PEPSI", 96000),
    ]
    assert draft["lines"][1]["note"] == "2 cans dented"
    assert _stock(api, staff, master_data["COCA"]) == 0  # a draft never touches stock


@pytest.mark.parametrize(
    ("change", "field"),
    [
        ({"lines": []}, "lines"),
        ({"supplier_id": None}, "supplier_id"),
        ({"lines": [{"product_id": 1, "quantity": 0, "unit_price": 1}]}, "lines.0.quantity"),
        ({"lines": [{"product_id": 1, "quantity": 1, "unit_price": -1}]}, "lines.0.unit_price"),
    ],
)
def test_invalid_receipt_is_rejected(
    api: TestClient,
    staff: dict[str, str],
    new_receipt: dict[str, Any],
    change: dict[str, Any],
    field: str,
) -> None:
    response = api.post(RECEIPTS, headers=staff, json={**new_receipt, **change})

    assert response.status_code == 422
    assert response.json()["error"]["details"][0]["field"] == field


def test_receipt_date_cannot_be_in_the_future(
    api: TestClient, staff: dict[str, str], new_receipt: dict[str, Any]
) -> None:
    tomorrow = (date.today() + timedelta(days=1)).isoformat()

    response = api.post(RECEIPTS, headers=staff, json={**new_receipt, "receipt_date": tomorrow})

    assert response.status_code == 400
    assert response.json()["error"]["details"] == {"field": "receipt_date"}


def test_supplier_must_exist_and_be_active(
    api: TestClient,
    staff: dict[str, str],
    manager: dict[str, str],
    new_receipt: dict[str, Any],
    master_data: dict[str, int],
) -> None:
    missing = api.post(RECEIPTS, headers=staff, json={**new_receipt, "supplier_id": 999})
    api.post(f"/api/v1/suppliers/{master_data['supplier']}/deactivate", headers=manager)
    inactive = api.post(RECEIPTS, headers=staff, json=new_receipt)

    assert missing.status_code == 400
    assert inactive.status_code == 400
    assert inactive.json()["error"]["message"] == "Supplier is inactive"


def test_line_products_must_exist_be_active_and_not_repeat(
    api: TestClient,
    staff: dict[str, str],
    manager: dict[str, str],
    new_receipt: dict[str, Any],
    master_data: dict[str, int],
) -> None:
    coca_line = new_receipt["lines"][0]
    repeated = api.post(
        RECEIPTS, headers=staff, json={**new_receipt, "lines": [coca_line, coca_line]}
    )
    missing = api.post(
        RECEIPTS,
        headers=staff,
        json={**new_receipt, "lines": [coca_line, {**coca_line, "product_id": 999}]},
    )
    api.post(f"/api/v1/products/{master_data['PEPSI']}/deactivate", headers=manager)
    inactive = api.post(RECEIPTS, headers=staff, json=new_receipt)

    for response in (repeated, missing, inactive):
        assert response.status_code == 400
        assert response.json()["error"]["details"] == {"field": "lines.1.product_id"}


# --- confirm ----------------------------------------------------------------------------


def test_confirm_adds_stock_and_records_movements(
    api: TestClient, staff: dict[str, str], draft: dict[str, Any], master_data: dict[str, int]
) -> None:
    response = api.post(f"{RECEIPTS}/{draft['id']}/confirm", headers=staff)

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "CONFIRMED"
    assert body["confirmed_by"] is not None and body["confirmed_at"] is not None
    assert _stock(api, staff, master_data["COCA"]) == 24
    assert _stock(api, staff, master_data["PEPSI"]) == 12

    movements = api.get(
        "/api/v1/inventory/movements", headers=staff, params={"movement_type": "RECEIPT"}
    ).json()["items"]
    assert {(m["sku"], m["quantity_change"]) for m in movements} == {("COCA", 24), ("PEPSI", 12)}
    assert {(m["document_id"], m["note"]) for m in movements} == {(draft["id"], draft["code"])}


def test_confirmed_receipt_is_locked(
    api: TestClient, staff: dict[str, str], draft: dict[str, Any], master_data: dict[str, int]
) -> None:
    """BR-02: a confirmed receipt cannot be edited, confirmed again or cancelled."""
    url = f"{RECEIPTS}/{draft['id']}"
    api.post(f"{url}/confirm", headers=staff)

    responses = [
        api.patch(url, headers=staff, json={"note": "changed"}),
        api.post(f"{url}/confirm", headers=staff),
        api.post(f"{url}/cancel", headers=staff),
    ]

    for response in responses:
        assert response.status_code == 409
        assert response.json()["error"]["code"] == "RECEIPT_NOT_DRAFT"
    assert _stock(api, staff, master_data["COCA"]) == 24  # not added twice
    assert api.delete(url, headers=staff).status_code == 405


def test_confirm_rechecks_products(
    api: TestClient,
    staff: dict[str, str],
    manager: dict[str, str],
    draft: dict[str, Any],
    master_data: dict[str, int],
) -> None:
    """A product deactivated after the draft was saved blocks confirmation - and
    nothing is added for the other lines either (NFR-020)."""
    api.post(f"/api/v1/products/{master_data['PEPSI']}/deactivate", headers=manager)

    response = api.post(f"{RECEIPTS}/{draft['id']}/confirm", headers=staff)

    assert response.status_code == 400
    assert response.json()["error"]["details"] == {"field": "lines.1.product_id"}
    assert api.get(f"{RECEIPTS}/{draft['id']}", headers=staff).json()["status"] == "DRAFT"
    assert _stock(api, staff, master_data["COCA"]) == 0


# --- edit and cancel a draft ------------------------------------------------------------


def test_edit_draft(
    api: TestClient, staff: dict[str, str], draft: dict[str, Any], master_data: dict[str, int]
) -> None:
    response = api.patch(
        f"{RECEIPTS}/{draft['id']}",
        headers=staff,
        json={
            "supplier_id": None,  # null = no change
            "note": "",  # "" clears the note
            "lines": [{"product_id": master_data["PEPSI"], "quantity": 5, "unit_price": 7000}],
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["supplier_id"] == master_data["supplier"]
    assert body["note"] is None
    assert [(line["sku"], line["quantity"]) for line in body["lines"]] == [("PEPSI", 5)]
    assert body["total_amount"] == 35000


def test_cancel_draft(
    api: TestClient, staff: dict[str, str], draft: dict[str, Any], master_data: dict[str, int]
) -> None:
    url = f"{RECEIPTS}/{draft['id']}"

    cancelled = api.post(f"{url}/cancel", headers=staff)
    confirm_after_cancel = api.post(f"{url}/confirm", headers=staff)

    assert cancelled.json()["status"] == "CANCELLED"
    assert confirm_after_cancel.status_code == 409
    assert _stock(api, staff, master_data["COCA"]) == 0


# --- read and permissions ---------------------------------------------------------------


def test_list_filters(
    api: TestClient,
    staff: dict[str, str],
    new_receipt: dict[str, Any],
    master_data: dict[str, int],
) -> None:
    coca_only = {**new_receipt, "lines": new_receipt["lines"][:1]}
    last_week = (date.today() - timedelta(days=7)).isoformat()
    old = api.post(RECEIPTS, headers=staff, json={**coca_only, "receipt_date": last_week}).json()
    recent = api.post(RECEIPTS, headers=staff, json=new_receipt).json()
    api.post(f"{RECEIPTS}/{recent['id']}/confirm", headers=staff)

    def ids(**params: Any) -> list[int]:
        body = api.get(RECEIPTS, headers=staff, params=params).json()
        return [receipt["id"] for receipt in body["items"]]

    assert ids() == [recent["id"], old["id"]]  # newest first
    assert ids(product_id=master_data["PEPSI"]) == [recent["id"]]
    assert ids(status="DRAFT") == [old["id"]]
    assert ids(date_to=last_week) == [old["id"]]  # date_to includes that day
    assert ids(date_from=date.today().isoformat()) == [recent["id"]]
    assert ids(supplier_id=master_data["supplier"]) == [recent["id"], old["id"]]


def test_manager_can_read_but_not_change(
    api: TestClient, manager: dict[str, str], draft: dict[str, Any], new_receipt: dict[str, Any]
) -> None:
    assert api.get(RECEIPTS, headers=manager).json()["total"] == 1
    assert api.get(f"{RECEIPTS}/{draft['id']}", headers=manager).status_code == 200
    assert api.post(RECEIPTS, headers=manager, json=new_receipt).status_code == 403
    assert api.post(f"{RECEIPTS}/{draft['id']}/confirm", headers=manager).status_code == 403


def test_admin_cannot_see_receipts(api: TestClient, make_user: Callable, login: Callable) -> None:
    make_user("admin", role="ADM")

    assert api.get(RECEIPTS, headers=login("admin")).status_code == 403


def test_missing_receipt_returns_404(api: TestClient, staff: dict[str, str]) -> None:
    assert api.get(f"{RECEIPTS}/999", headers=staff).status_code == 404
    assert api.post(f"{RECEIPTS}/999/confirm", headers=staff).status_code == 404
