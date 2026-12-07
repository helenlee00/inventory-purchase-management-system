from collections.abc import Callable
from datetime import date, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient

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
    """COCA (24 in stock), PEPSI (12 in stock) and FANTA (never stocked)."""
    supplier = api.post("/api/v1/suppliers", headers=manager, json={"name": "ABC Trading"})
    category = api.post("/api/v1/categories", headers=manager, json={"name": "Beverages"})
    ids = {}
    for sku in ("COCA", "PEPSI", "FANTA"):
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
    _receive(api, staff, supplier.json()["id"], {ids["COCA"]: 24, ids["PEPSI"]: 12})
    return ids


def _receive(
    api: TestClient, staff: dict[str, str], supplier_id: int, quantities: dict[int, int]
) -> None:
    lines = [
        {"product_id": pid, "quantity": qty, "unit_price": 1} for pid, qty in quantities.items()
    ]
    receipt = api.post(
        "/api/v1/goods-receipts", headers=staff, json={"supplier_id": supplier_id, "lines": lines}
    ).json()
    api.post(f"/api/v1/goods-receipts/{receipt['id']}/confirm", headers=staff)


@pytest.fixture
def draft(api: TestClient, staff: dict[str, str], products: dict[str, int]) -> dict[str, Any]:
    response = api.post(COUNTS, headers=staff, json={"note": "Month-end count"})
    assert response.status_code == 201, response.text
    return response.json()


def _count_all(
    api: TestClient, staff: dict[str, str], draft: dict[str, Any], counted: dict[int, float]
) -> dict[str, Any]:
    lines = [{"product_id": pid, "counted_quantity": qty} for pid, qty in counted.items()]
    response = api.patch(f"{COUNTS}/{draft['id']}", headers=staff, json={"lines": lines})
    assert response.status_code == 200, response.text
    return response.json()


def _stock(api: TestClient, headers: dict[str, str], product_id: int) -> float:
    return api.get(f"/api/v1/inventory/{product_id}", headers=headers).json()["quantity"]


# --- create -----------------------------------------------------------------------------


def test_create_lists_every_product_with_its_system_quantity(draft: dict[str, Any]) -> None:
    assert draft["status"] == "DRAFT"
    assert draft["code"] == f"SC-{draft['id']:06d}"
    assert draft["count_date"] == date.today().isoformat()
    assert draft["note"] == "Month-end count"
    assert [
        (line["sku"], line["system_quantity"], line["counted_quantity"], line["variance"])
        for line in draft["lines"]
    ] == [("COCA", 24, None, None), ("FANTA", 0, None, None), ("PEPSI", 12, None, None)]
    assert (draft["counted_lines"], draft["variance_lines"]) == (0, 0)


def test_default_list_skips_inactive_products_without_stock(
    api: TestClient, staff: dict[str, str], manager: dict[str, str], products: dict[str, int]
) -> None:
    """Inactive products are counted only if they still have stock."""
    for sku in ("COCA", "FANTA"):
        api.post(f"/api/v1/products/{products[sku]}/deactivate", headers=manager)

    count = api.post(COUNTS, headers=staff, json={}).json()

    assert [line["sku"] for line in count["lines"]] == ["COCA", "PEPSI"]


def test_count_only_chosen_products(
    api: TestClient, staff: dict[str, str], products: dict[str, int]
) -> None:
    response = api.post(COUNTS, headers=staff, json={"product_ids": [products["PEPSI"]]})

    assert [line["sku"] for line in response.json()["lines"]] == ["PEPSI"]


@pytest.mark.parametrize(
    ("product_ids", "field"),
    [([999], "product_ids.0"), ("twice", "product_ids.1")],
)
def test_chosen_products_must_exist_and_not_repeat(
    api: TestClient,
    staff: dict[str, str],
    products: dict[str, int],
    product_ids: Any,
    field: str,
) -> None:
    if product_ids == "twice":
        product_ids = [products["COCA"], products["COCA"]]

    response = api.post(COUNTS, headers=staff, json={"product_ids": product_ids})

    assert response.status_code == 400
    assert response.json()["error"]["details"] == {"field": field}


def test_count_date_cannot_be_in_the_future(
    api: TestClient, staff: dict[str, str], products: dict[str, int]
) -> None:
    tomorrow = (date.today() + timedelta(days=1)).isoformat()

    response = api.post(COUNTS, headers=staff, json={"count_date": tomorrow})

    assert response.status_code == 400
    assert response.json()["error"]["details"] == {"field": "count_date"}


def test_nothing_to_count(api: TestClient, staff: dict[str, str]) -> None:
    assert api.post(COUNTS, headers=staff, json={}).status_code == 400


# --- counting ---------------------------------------------------------------------------


def test_save_counted_quantities_bit_by_bit(
    api: TestClient, staff: dict[str, str], draft: dict[str, Any], products: dict[str, int]
) -> None:
    _count_all(api, staff, draft, {products["COCA"]: 22})
    body = _count_all(api, staff, draft, {products["PEPSI"]: 12.5})

    lines = {line["sku"]: line for line in body["lines"]}
    assert (lines["COCA"]["counted_quantity"], lines["COCA"]["variance"]) == (22, -2)
    assert (lines["PEPSI"]["counted_quantity"], lines["PEPSI"]["variance"]) == (12.5, 0.5)
    assert lines["FANTA"]["counted_quantity"] is None  # not touched
    assert (body["counted_lines"], body["variance_lines"]) == (2, 2)


def test_counted_quantity_can_be_cleared_but_not_negative(
    api: TestClient, staff: dict[str, str], draft: dict[str, Any], products: dict[str, int]
) -> None:
    url = f"{COUNTS}/{draft['id']}"
    _count_all(api, staff, draft, {products["COCA"]: 22})

    cleared = api.patch(
        url,
        headers=staff,
        json={"lines": [{"product_id": products["COCA"], "counted_quantity": None}]},
    )
    negative = api.patch(
        url,
        headers=staff,
        json={"lines": [{"product_id": products["COCA"], "counted_quantity": -1}]},
    )

    assert cleared.json()["counted_lines"] == 0
    assert negative.status_code == 422
    assert negative.json()["error"]["details"][0]["field"] == "lines.0.counted_quantity"


def test_only_products_on_the_count_can_be_counted_once(
    api: TestClient, staff: dict[str, str], products: dict[str, int]
) -> None:
    count = api.post(COUNTS, headers=staff, json={"product_ids": [products["COCA"]]}).json()
    url = f"{COUNTS}/{count['id']}"
    coca = {"product_id": products["COCA"], "counted_quantity": 1}

    not_on_count = api.patch(
        url,
        headers=staff,
        json={"lines": [{"product_id": products["PEPSI"], "counted_quantity": 1}]},
    )
    twice = api.patch(url, headers=staff, json={"lines": [coca, coca]})

    assert not_on_count.json()["error"]["details"] == {"field": "lines.0.product_id"}
    assert twice.json()["error"]["details"] == {"field": "lines.1.product_id"}


# --- complete ---------------------------------------------------------------------------


def test_complete_records_variances_without_changing_stock(
    api: TestClient,
    staff: dict[str, str],
    draft: dict[str, Any],
    products: dict[str, int],
    attach_photo: Callable,
) -> None:
    _count_all(
        api, staff, draft, {products["COCA"]: 22, products["PEPSI"]: 12, products["FANTA"]: 0}
    )
    attach_photo(draft["id"], staff)

    response = api.post(f"{COUNTS}/{draft['id']}/complete", headers=staff)

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "COMPLETED"
    assert body["completed_by"] is not None and body["completed_at"] is not None
    assert body["variance_lines"] == 1
    assert _stock(api, staff, products["COCA"]) == 24  # a count never changes stock


def test_every_product_must_be_counted_before_completing(
    api: TestClient, staff: dict[str, str], draft: dict[str, Any], products: dict[str, int]
) -> None:
    _count_all(api, staff, draft, {products["COCA"]: 24})

    response = api.post(f"{COUNTS}/{draft['id']}/complete", headers=staff)

    assert response.status_code == 400
    error = response.json()["error"]
    assert error["message"] == "2 product(s) not counted yet: FANTA, PEPSI"
    assert error["details"] == {"product_ids": [products["FANTA"], products["PEPSI"]]}


def test_complete_uses_the_system_quantity_of_that_moment(
    api: TestClient, staff: dict[str, str], draft: dict[str, Any], products: dict[str, int]
) -> None:
    """Stock that arrived while people were counting is part of the comparison."""
    supplier_id = api.get("/api/v1/suppliers", headers=staff).json()["items"][0]["id"]
    _receive(api, staff, supplier_id, {products["COCA"]: 6})  # 24 -> 30 during the count
    _count_all(
        api, staff, draft, {products["COCA"]: 30, products["PEPSI"]: 12, products["FANTA"]: 0}
    )

    body = api.post(f"{COUNTS}/{draft['id']}/complete", headers=staff).json()

    coca = next(line for line in body["lines"] if line["sku"] == "COCA")
    assert (coca["system_quantity"], coca["variance"]) == (30, 0)
    assert body["variance_lines"] == 0


def test_completed_count_is_locked(
    api: TestClient, staff: dict[str, str], draft: dict[str, Any], products: dict[str, int]
) -> None:
    url = f"{COUNTS}/{draft['id']}"
    _count_all(
        api, staff, draft, {products["COCA"]: 24, products["PEPSI"]: 12, products["FANTA"]: 0}
    )
    api.post(f"{url}/complete", headers=staff)

    responses = [
        api.patch(url, headers=staff, json={"note": "changed"}),
        api.post(f"{url}/complete", headers=staff),
        api.post(f"{url}/cancel", headers=staff),
    ]

    for response in responses:
        assert response.status_code == 409
        assert response.json()["error"]["code"] == "COUNT_NOT_DRAFT"
    assert api.delete(url, headers=staff).status_code == 405


def test_cancel_draft(api: TestClient, staff: dict[str, str], draft: dict[str, Any]) -> None:
    url = f"{COUNTS}/{draft['id']}"

    cancelled = api.post(f"{url}/cancel", headers=staff)

    assert cancelled.json()["status"] == "CANCELLED"
    assert api.post(f"{url}/complete", headers=staff).status_code == 409


def test_variances_are_in_the_audit_log(
    api: TestClient,
    staff: dict[str, str],
    draft: dict[str, Any],
    products: dict[str, int],
    make_user: Callable,
    login: Callable,
    attach_photo: Callable,
) -> None:
    _count_all(
        api, staff, draft, {products["COCA"]: 22, products["PEPSI"]: 12, products["FANTA"]: 0}
    )
    attach_photo(draft["id"], staff, name="shelf-a.png")
    api.post(f"{COUNTS}/{draft['id']}/complete", headers=staff)
    make_user("admin", role="ADM")

    logs = api.get(
        "/api/v1/audit-logs", headers=login("admin"), params={"entity_type": "STOCK_COUNT"}
    ).json()["items"]

    assert [log["action"] for log in logs] == ["COMPLETE", "UPDATE", "CREATE"]
    assert logs[0]["changes"]["count.COCA"] == {"old": 24, "new": 22}
    assert "count.PEPSI" not in logs[0]["changes"]  # no difference, not listed
    assert logs[1]["changes"] == {"attachment": {"old": None, "new": "shelf-a.png"}}
    assert logs[2]["changes"]["lines"]["new"][0] == {
        "sku": "COCA",
        "system_quantity": 24,
        "counted_quantity": None,
    }


# --- read and permissions ---------------------------------------------------------------


def test_list_filters(api: TestClient, staff: dict[str, str], products: dict[str, int]) -> None:
    last_week = (date.today() - timedelta(days=7)).isoformat()
    old = api.post(
        COUNTS, headers=staff, json={"count_date": last_week, "product_ids": [products["COCA"]]}
    ).json()
    recent = api.post(COUNTS, headers=staff, json={"product_ids": [products["PEPSI"]]}).json()
    api.post(f"{COUNTS}/{old['id']}/cancel", headers=staff)

    def ids(**params: Any) -> list[int]:
        body = api.get(COUNTS, headers=staff, params=params).json()
        return [count["id"] for count in body["items"]]

    assert ids() == [recent["id"], old["id"]]  # newest first
    assert ids(status="DRAFT") == [recent["id"]]
    assert ids(product_id=products["COCA"]) == [old["id"]]
    assert ids(date_to=last_week) == [old["id"]]
    assert ids(date_from=date.today().isoformat()) == [recent["id"]]


def test_manager_can_read_but_not_count(
    api: TestClient, manager: dict[str, str], draft: dict[str, Any]
) -> None:
    assert api.get(COUNTS, headers=manager).json()["total"] == 1
    assert api.get(f"{COUNTS}/{draft['id']}", headers=manager).status_code == 200
    assert api.post(COUNTS, headers=manager, json={}).status_code == 403
    assert api.post(f"{COUNTS}/{draft['id']}/complete", headers=manager).status_code == 403


def test_admin_cannot_see_counts(api: TestClient, make_user: Callable, login: Callable) -> None:
    make_user("admin", role="ADM")

    assert api.get(COUNTS, headers=login("admin")).status_code == 403


def test_missing_count_returns_404(api: TestClient, staff: dict[str, str]) -> None:
    assert api.get(f"{COUNTS}/999", headers=staff).status_code == 404
    assert api.post(f"{COUNTS}/999/complete", headers=staff).status_code == 404
