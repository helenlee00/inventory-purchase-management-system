from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from warehouse_inventory_backend.modules.warehouses.models import DEFAULT_WAREHOUSE_NAME
from warehouse_inventory_backend.modules.warehouses.service import get_default_warehouse

WAREHOUSES = "/api/v1/warehouses"


@pytest.fixture
def manager(make_user: Callable, login: Callable) -> dict[str, str]:
    make_user("mgr", role="MGR")
    return login("mgr")


@pytest.fixture
def staff(make_user: Callable, login: Callable) -> dict[str, str]:
    make_user("wh", role="WH")
    return login("wh")


def test_there_is_exactly_one_warehouse(api: TestClient, staff: dict[str, str]) -> None:
    response = api.get(WAREHOUSES, headers=staff)

    assert response.status_code == 200
    assert [w["name"] for w in response.json()] == [DEFAULT_WAREHOUSE_NAME]


def test_manager_can_rename_and_set_address(api: TestClient, manager: dict[str, str]) -> None:
    warehouse_id = api.get(WAREHOUSES, headers=manager).json()[0]["id"]

    response = api.patch(
        f"{WAREHOUSES}/{warehouse_id}",
        headers=manager,
        json={"name": "Kho Quan 1", "address": "1 Nguyen Hue, District 1"},
    )

    assert response.status_code == 200
    assert response.json()["name"] == "Kho Quan 1"
    assert response.json()["address"] == "1 Nguyen Hue, District 1"


def test_null_name_means_no_change(api: TestClient, manager: dict[str, str]) -> None:
    warehouse_id = api.get(WAREHOUSES, headers=manager).json()[0]["id"]

    response = api.patch(f"{WAREHOUSES}/{warehouse_id}", headers=manager, json={"name": None})

    assert response.json()["name"] == DEFAULT_WAREHOUSE_NAME


def test_staff_cannot_edit(api: TestClient, staff: dict[str, str]) -> None:
    warehouse_id = api.get(WAREHOUSES, headers=staff).json()[0]["id"]

    response = api.patch(f"{WAREHOUSES}/{warehouse_id}", headers=staff, json={"name": "X"})

    assert response.status_code == 403


def test_warehouses_cannot_be_created_or_deleted(api: TestClient, manager: dict[str, str]) -> None:
    warehouse_id = api.get(WAREHOUSES, headers=manager).json()[0]["id"]

    assert api.post(WAREHOUSES, headers=manager, json={"name": "Second"}).status_code == 405
    assert api.delete(f"{WAREHOUSES}/{warehouse_id}", headers=manager).status_code == 405


def test_reading_requires_login(api: TestClient) -> None:
    assert api.get(WAREHOUSES).status_code == 401


def test_missing_warehouse_returns_404(api: TestClient, manager: dict[str, str]) -> None:
    assert api.get(f"{WAREHOUSES}/999", headers=manager).status_code == 404


def test_default_warehouse_helper(session_factory: sessionmaker[Session]) -> None:
    with session_factory() as db:
        assert get_default_warehouse(db).name == DEFAULT_WAREHOUSE_NAME
