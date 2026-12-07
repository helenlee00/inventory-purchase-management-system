from collections.abc import Callable
from datetime import date, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.conftest import TINY_PNG

ADJUSTMENTS = "/api/v1/stock-adjustments"
COUNTS = "/api/v1/stock-counts"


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
    """COCA (24 in stock) and PEPSI (12 in stock)."""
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
                {"product_id": ids["COCA"], "quantity": 24, "unit_price": 1},
                {"product_id": ids["PEPSI"], "quantity": 12, "unit_price": 1},
            ],
        },
    ).json()
    api.post(f"/api/v1/goods-receipts/{receipt['id']}/confirm", headers=staff)
    return ids


def _completed_count(
    api: TestClient, staff: dict[str, str], counted: dict[int, float]
) -> dict[str, Any]:
    count = api.post(COUNTS, headers=staff, json={"product_ids": list(counted)}).json()
    lines = [{"product_id": pid, "counted_quantity": qty} for pid, qty in counted.items()]
    api.patch(f"{COUNTS}/{count['id']}", headers=staff, json={"lines": lines})
    api.post(  # evidence photo: required when the count finds a difference
        f"{COUNTS}/{count['id']}/attachments",
        headers=staff,
        files={"file": ("shelf.png", TINY_PNG, "image/png")},
    )
    response = api.post(f"{COUNTS}/{count['id']}/complete", headers=staff)
    assert response.status_code == 200, response.text
    return response.json()


@pytest.fixture
def count(api: TestClient, staff: dict[str, str], products: dict[str, int]) -> dict[str, Any]:
    """2 COCA missing, PEPSI as expected."""
    return _completed_count(api, staff, {products["COCA"]: 22, products["PEPSI"]: 12})


def _stock(api: TestClient, headers: dict[str, str], product_id: int) -> float:
    return api.get(f"/api/v1/inventory/{product_id}", headers=headers).json()["quantity"]


# --- adjust -----------------------------------------------------------------------------


def test_adjustment_sets_stock_to_the_counted_quantity(
    api: TestClient,
    manager: dict[str, str],
    count: dict[str, Any],
    products: dict[str, int],
) -> None:
    response = api.post(
        ADJUSTMENTS, headers=manager, json={"count_id": count["id"], "reason": "Broken cans"}
    )

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["code"] == f"SA-{body['id']:06d}"
    assert (body["count_id"], body["count_code"]) == (count["id"], count["code"])
    assert body["reason"] == "Broken cans"
    assert body["adjustment_date"] == date.today().isoformat()
    assert body["created_by_name"] == "Mgr"
    # Only products with a difference get a line.
    assert [
        (line["sku"], line["quantity_before"], line["quantity_change"], line["quantity_after"])
        for line in body["lines"]
    ] == [("COCA", 24, -2, 22)]
    assert _stock(api, manager, products["COCA"]) == 22
    assert _stock(api, manager, products["PEPSI"]) == 12


def test_adjustment_can_also_add_stock(
    api: TestClient, staff: dict[str, str], manager: dict[str, str], products: dict[str, int]
) -> None:
    extra = _completed_count(api, staff, {products["PEPSI"]: 13.5})

    api.post(ADJUSTMENTS, headers=manager, json={"count_id": extra["id"], "reason": "Found"})

    assert _stock(api, manager, products["PEPSI"]) == 13.5


def test_adjustment_records_movements_and_audit(
    api: TestClient,
    manager: dict[str, str],
    count: dict[str, Any],
    make_user: Callable,
    login: Callable,
) -> None:
    adjustment = api.post(
        ADJUSTMENTS, headers=manager, json={"count_id": count["id"], "reason": "Broken cans"}
    ).json()

    movements = api.get(
        "/api/v1/inventory/movements", headers=manager, params={"movement_type": "ADJUSTMENT"}
    ).json()["items"]
    assert [(m["sku"], m["quantity_change"], m["balance_after"]) for m in movements] == [
        ("COCA", -2, 22)
    ]
    assert movements[0]["document_id"] == adjustment["id"]
    assert movements[0]["note"] == f"{adjustment['code']}: Broken cans"

    make_user("admin", role="ADM")
    log = api.get(
        "/api/v1/audit-logs", headers=login("admin"), params={"entity_type": "STOCK_ADJUSTMENT"}
    ).json()["items"][0]
    assert (log["action"], log["reason"], log["actor_name"]) == ("CREATE", "Broken cans", "Mgr")
    assert log["changes"]["stock.COCA"] == {"old": 24, "new": 22}  # BR-04: before/after


@pytest.mark.parametrize("reason", ["", "   "])
def test_reason_is_required(
    api: TestClient, manager: dict[str, str], count: dict[str, Any], reason: str
) -> None:
    """BR-04."""
    response = api.post(
        ADJUSTMENTS, headers=manager, json={"count_id": count["id"], "reason": reason}
    )

    assert response.status_code == 422
    assert response.json()["error"]["details"][0]["field"] == "reason"


def test_adjustment_date_cannot_be_in_the_future(
    api: TestClient, manager: dict[str, str], count: dict[str, Any]
) -> None:
    tomorrow = (date.today() + timedelta(days=1)).isoformat()

    response = api.post(
        ADJUSTMENTS,
        headers=manager,
        json={"count_id": count["id"], "reason": "x", "adjustment_date": tomorrow},
    )

    assert response.status_code == 400
    assert response.json()["error"]["details"] == {"field": "adjustment_date"}


def test_count_must_exist_and_be_completed(
    api: TestClient, staff: dict[str, str], manager: dict[str, str], products: dict[str, int]
) -> None:
    draft = api.post(COUNTS, headers=staff, json={}).json()

    missing = api.post(ADJUSTMENTS, headers=manager, json={"count_id": 999, "reason": "x"})
    not_done = api.post(ADJUSTMENTS, headers=manager, json={"count_id": draft["id"], "reason": "x"})

    for response in (missing, not_done):
        assert response.status_code == 400
        assert response.json()["error"]["details"] == {"field": "count_id"}


def test_count_without_differences_cannot_be_adjusted(
    api: TestClient, staff: dict[str, str], manager: dict[str, str], products: dict[str, int]
) -> None:
    exact = _completed_count(api, staff, {products["COCA"]: 24})

    response = api.post(ADJUSTMENTS, headers=manager, json={"count_id": exact["id"], "reason": "x"})

    assert response.status_code == 400
    assert "nothing to adjust" in response.json()["error"]["message"]


def test_count_can_be_adjusted_only_once(
    api: TestClient, manager: dict[str, str], count: dict[str, Any], products: dict[str, int]
) -> None:
    body = {"count_id": count["id"], "reason": "Broken cans"}

    first = api.post(ADJUSTMENTS, headers=manager, json=body)
    second = api.post(ADJUSTMENTS, headers=manager, json=body)

    assert first.status_code == 201
    assert second.status_code == 409
    assert second.json()["error"]["code"] == "COUNT_ALREADY_ADJUSTED"
    assert _stock(api, manager, products["COCA"]) == 22  # not taken out twice


def test_stock_changed_since_count_blocks_the_adjustment(
    api: TestClient,
    staff: dict[str, str],
    manager: dict[str, str],
    products: dict[str, int],
) -> None:
    """If goods moved after the count, its differences are out of date: nothing is
    adjusted, not even the products that did not move (NFR-020)."""
    count = _completed_count(api, staff, {products["COCA"]: 22, products["PEPSI"]: 10})
    issue = api.post(
        "/api/v1/stock-issues",
        headers=staff,
        json={"issue_type": "SALE", "lines": [{"product_id": products["PEPSI"], "quantity": 1}]},
    ).json()
    api.post(f"/api/v1/stock-issues/{issue['id']}/confirm", headers=staff)  # PEPSI 12 -> 11

    response = api.post(ADJUSTMENTS, headers=manager, json={"count_id": count["id"], "reason": "x"})

    assert response.status_code == 409
    error = response.json()["error"]
    assert error["code"] == "STOCK_CHANGED_SINCE_COUNT"
    assert error["details"] == {
        "product_id": products["PEPSI"],
        "sku": "PEPSI",
        "counted_against": 12,
        "current": 11,
    }
    assert _stock(api, manager, products["COCA"]) == 24  # rolled back
    assert api.get(ADJUSTMENTS, headers=manager).json()["total"] == 0


def test_count_shows_its_adjustment(
    api: TestClient,
    staff: dict[str, str],
    manager: dict[str, str],
    count: dict[str, Any],
    products: dict[str, int],
) -> None:
    waiting = _completed_count(api, staff, {products["PEPSI"]: 11})
    adjustment = api.post(
        ADJUSTMENTS, headers=manager, json={"count_id": count["id"], "reason": "x"}
    ).json()

    def ids(**params: Any) -> list[int]:
        body = api.get(COUNTS, headers=manager, params=params).json()
        return [item["id"] for item in body["items"]]

    assert (
        api.get(f"{COUNTS}/{count['id']}", headers=manager).json()["adjustment_id"]
        == (adjustment["id"])
    )
    assert ids(status="COMPLETED", adjusted=False) == [waiting["id"]]  # still to adjust
    assert ids(adjusted=True) == [count["id"]]


# --- read and permissions ---------------------------------------------------------------


def test_list_filters(
    api: TestClient, staff: dict[str, str], manager: dict[str, str], products: dict[str, int]
) -> None:
    coca = _completed_count(api, staff, {products["COCA"]: 20})
    pepsi = _completed_count(api, staff, {products["PEPSI"]: 10})
    last_week = (date.today() - timedelta(days=7)).isoformat()
    old = api.post(
        ADJUSTMENTS,
        headers=manager,
        json={"count_id": coca["id"], "reason": "x", "adjustment_date": last_week},
    ).json()
    recent = api.post(
        ADJUSTMENTS, headers=manager, json={"count_id": pepsi["id"], "reason": "y"}
    ).json()

    def ids(**params: Any) -> list[int]:
        body = api.get(ADJUSTMENTS, headers=staff, params=params).json()
        return [item["id"] for item in body["items"]]

    assert ids() == [recent["id"], old["id"]]  # newest first
    assert ids(product_id=products["COCA"]) == [old["id"]]
    assert ids(count_id=pepsi["id"]) == [recent["id"]]
    assert ids(date_to=last_week) == [old["id"]]
    assert ids(date_from=date.today().isoformat()) == [recent["id"]]
    assert api.get(f"{ADJUSTMENTS}/{old['id']}", headers=staff).json()["reason"] == "x"


def test_only_manager_can_adjust(
    api: TestClient,
    staff: dict[str, str],
    count: dict[str, Any],
    make_user: Callable,
    login: Callable,
) -> None:
    """FR-055: warehouse staff can read adjustments but not make them."""
    make_user("admin", role="ADM")
    body = {"count_id": count["id"], "reason": "x"}

    assert api.post(ADJUSTMENTS, headers=staff, json=body).status_code == 403
    assert api.get(ADJUSTMENTS, headers=staff).status_code == 200
    assert api.get(ADJUSTMENTS, headers=login("admin")).status_code == 403


def test_adjustments_cannot_be_changed(
    api: TestClient, manager: dict[str, str], count: dict[str, Any]
) -> None:
    adjustment = api.post(
        ADJUSTMENTS, headers=manager, json={"count_id": count["id"], "reason": "x"}
    ).json()
    url = f"{ADJUSTMENTS}/{adjustment['id']}"

    assert api.patch(url, headers=manager, json={"reason": "y"}).status_code == 405
    assert api.delete(url, headers=manager).status_code == 405


def test_missing_adjustment_returns_404(api: TestClient, manager: dict[str, str]) -> None:
    assert api.get(f"{ADJUSTMENTS}/999", headers=manager).status_code == 404
