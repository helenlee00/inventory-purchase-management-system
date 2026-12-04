from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient

PRODUCTS = "/api/v1/products"
CATEGORIES = "/api/v1/categories"


@pytest.fixture
def manager(make_user: Callable, login: Callable) -> dict[str, str]:
    make_user("mgr", role="MGR")
    return login("mgr")


@pytest.fixture
def staff(make_user: Callable, login: Callable) -> dict[str, str]:
    make_user("wh", role="WH")
    return login("wh")


@pytest.fixture
def category_id(api: TestClient, manager: dict[str, str]) -> int:
    return api.post(CATEGORIES, headers=manager, json={"name": "Beverages"}).json()["id"]


@pytest.fixture
def new_product(category_id: int) -> dict[str, object]:
    return {
        "sku": " du-coca-330 ",
        "name": "Coca-Cola can 330ml",
        "category_id": category_id,
        "base_unit": "can",
        "minimum_stock": 24,
    }


def test_manager_creates_product(
    api: TestClient, manager: dict[str, str], new_product: dict[str, object]
) -> None:
    response = api.post(PRODUCTS, headers=manager, json=new_product)

    assert response.status_code == 201
    body = response.json()
    assert body["sku"] == "DU-COCA-330"
    assert body["category_name"] == "Beverages"
    assert body["minimum_stock"] == 24
    assert body["status"] == "ACTIVE"
    assert "quantity" not in body and "stock" not in body  # BR-01: no stock on product


def test_sku_must_be_unique_ignoring_case(
    api: TestClient, manager: dict[str, str], new_product: dict[str, object]
) -> None:
    api.post(PRODUCTS, headers=manager, json=new_product)

    response = api.post(PRODUCTS, headers=manager, json={**new_product, "sku": "DU-COCA-330"})

    assert response.status_code == 409
    assert response.json()["error"]["details"] == {"field": "sku"}


@pytest.mark.parametrize("field", ["sku", "name", "category_id", "base_unit"])
def test_required_fields(
    api: TestClient, manager: dict[str, str], new_product: dict[str, object], field: str
) -> None:
    payload = {k: v for k, v in new_product.items() if k != field}

    response = api.post(PRODUCTS, headers=manager, json=payload)

    assert response.status_code == 422
    assert response.json()["error"]["details"][0]["field"] == field


@pytest.mark.parametrize(
    ("field", "value"),
    [("sku", "has space"), ("name", "   "), ("base_unit", ""), ("minimum_stock", -1)],
)
def test_invalid_values(
    api: TestClient,
    manager: dict[str, str],
    new_product: dict[str, object],
    field: str,
    value: object,
) -> None:
    response = api.post(PRODUCTS, headers=manager, json={**new_product, field: value})

    assert response.status_code == 422
    assert response.json()["error"]["details"][0]["field"] == field


def test_category_must_exist(
    api: TestClient, manager: dict[str, str], new_product: dict[str, object]
) -> None:
    response = api.post(PRODUCTS, headers=manager, json={**new_product, "category_id": 999})

    assert response.status_code == 400
    assert response.json()["error"]["details"] == {"field": "category_id"}


def test_category_must_be_active(
    api: TestClient, manager: dict[str, str], new_product: dict[str, object], category_id: int
) -> None:
    api.post(f"{CATEGORIES}/{category_id}/deactivate", headers=manager)

    response = api.post(PRODUCTS, headers=manager, json=new_product)

    assert response.status_code == 400
    assert response.json()["error"]["message"] == "Category is inactive"


def test_staff_can_read_but_not_change(
    api: TestClient,
    manager: dict[str, str],
    staff: dict[str, str],
    new_product: dict[str, object],
) -> None:
    api.post(PRODUCTS, headers=manager, json=new_product)

    assert api.get(PRODUCTS, headers=staff).json()["total"] == 1
    assert api.post(PRODUCTS, headers=staff, json=new_product).status_code == 403


def test_search_and_filter(
    api: TestClient, manager: dict[str, str], new_product: dict[str, object], category_id: int
) -> None:
    other_category = api.post(CATEGORIES, headers=manager, json={"name": "Snacks"}).json()["id"]
    api.post(PRODUCTS, headers=manager, json=new_product)
    api.post(
        PRODUCTS,
        headers=manager,
        json={**new_product, "sku": "BK-OREO", "name": "Oreo", "category_id": other_category},
    )

    by_sku = api.get(PRODUCTS, headers=manager, params={"search": "coca"}).json()
    by_category = api.get(PRODUCTS, headers=manager, params={"category_id": other_category}).json()

    assert [p["sku"] for p in by_sku["items"]] == ["DU-COCA-330"]
    assert [p["sku"] for p in by_category["items"]] == ["BK-OREO"]


def test_update_ignores_null_and_checks_new_category(
    api: TestClient, manager: dict[str, str], new_product: dict[str, object]
) -> None:
    product = api.post(PRODUCTS, headers=manager, json=new_product).json()
    inactive = api.post(CATEGORIES, headers=manager, json={"name": "Old"}).json()["id"]
    api.post(f"{CATEGORIES}/{inactive}/deactivate", headers=manager)

    renamed = api.patch(
        f"{PRODUCTS}/{product['id']}",
        headers=manager,
        json={"name": "Coca-Cola 330ml", "sku": None, "minimum_stock": None},
    )
    moved = api.patch(
        f"{PRODUCTS}/{product['id']}", headers=manager, json={"category_id": inactive}
    )

    assert renamed.status_code == 200
    assert renamed.json()["name"] == "Coca-Cola 330ml"
    assert renamed.json()["sku"] == "DU-COCA-330"
    assert renamed.json()["minimum_stock"] == 24
    assert moved.status_code == 400


def test_deactivate_and_activate(
    api: TestClient, manager: dict[str, str], new_product: dict[str, object]
) -> None:
    product = api.post(PRODUCTS, headers=manager, json=new_product).json()

    deactivated = api.post(f"{PRODUCTS}/{product['id']}/deactivate", headers=manager)
    active_only = api.get(PRODUCTS, headers=manager, params={"status": "ACTIVE"}).json()
    activated = api.post(f"{PRODUCTS}/{product['id']}/activate", headers=manager)

    assert deactivated.json()["status"] == "INACTIVE"
    assert active_only["total"] == 0
    assert activated.json()["status"] == "ACTIVE"


def test_products_cannot_be_deleted(
    api: TestClient, manager: dict[str, str], new_product: dict[str, object]
) -> None:
    product = api.post(PRODUCTS, headers=manager, json=new_product).json()

    assert api.delete(f"{PRODUCTS}/{product['id']}", headers=manager).status_code == 405


def test_missing_product_returns_404(api: TestClient, manager: dict[str, str]) -> None:
    assert api.get(f"{PRODUCTS}/999", headers=manager).status_code == 404
