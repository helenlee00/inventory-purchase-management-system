from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient

CATEGORIES = "/api/v1/categories"


@pytest.fixture
def manager(make_user: Callable, login: Callable) -> dict[str, str]:
    make_user("mgr", role="MGR")
    return login("mgr")


@pytest.fixture
def staff(make_user: Callable, login: Callable) -> dict[str, str]:
    make_user("wh", role="WH")
    return login("wh")


def test_manager_creates_category(api: TestClient, manager: dict[str, str]):
    response = api.post(
        CATEGORIES, headers=manager, json={"name": " Beverages ", "description": ""}
    )

    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "Beverages"
    assert body["description"] is None
    assert body["status"] == "ACTIVE"


def test_name_must_be_unique_ignoring_case(api: TestClient, manager: dict[str, str]) -> None:
    api.post(CATEGORIES, headers=manager, json={"name": "Beverages"})

    response = api.post(CATEGORIES, headers=manager, json={"name": "BEVERAGES"})

    assert response.status_code == 409
    assert response.json()["error"]["details"] == {"field": "name"}


def test_blank_name_is_rejected(api: TestClient, manager: dict[str, str]) -> None:
    response = api.post(CATEGORIES, headers=manager, json={"name": "   "})

    assert response.status_code == 422
    assert response.json()["error"]["details"][0]["field"] == "name"


def test_staff_can_read_but_not_change(
    api: TestClient, manager: dict[str, str], staff: dict[str, str]
) -> None:
    api.post(CATEGORIES, headers=manager, json={"name": "Beverages"})

    assert api.get(CATEGORIES, headers=staff).json()["total"] == 1
    assert api.post(CATEGORIES, headers=staff, json={"name": "Snacks"}).status_code == 403


def test_reading_requires_login(api: TestClient) -> None:
    assert api.get(CATEGORIES).status_code == 401


def test_update_and_null_means_no_change(api: TestClient, manager: dict[str, str]) -> None:
    created = api.post(
        CATEGORIES, headers=manager, json={"name": "Beverages", "description": "Drinks"}
    ).json()

    response = api.patch(
        f"{CATEGORIES}/{created['id']}", headers=manager, json={"name": None, "description": None}
    )

    assert response.status_code == 200
    assert response.json()["name"] == "Beverages"
    assert response.json()["description"] is None


def test_deactivate_and_activate(api: TestClient, manager: dict[str, str]) -> None:
    created = api.post(CATEGORIES, headers=manager, json={"name": "Beverages"}).json()

    deactivated = api.post(f"{CATEGORIES}/{created['id']}/deactivate", headers=manager)
    active_only = api.get(CATEGORIES, headers=manager, params={"status": "ACTIVE"}).json()
    activated = api.post(f"{CATEGORIES}/{created['id']}/activate", headers=manager)

    assert deactivated.json()["status"] == "INACTIVE"
    assert active_only["total"] == 0
    assert activated.json()["status"] == "ACTIVE"


def test_there_is_no_delete_endpoint(api: TestClient, manager: dict[str, str]) -> None:
    created = api.post(CATEGORIES, headers=manager, json={"name": "Beverages"}).json()

    assert api.delete(f"{CATEGORIES}/{created['id']}", headers=manager).status_code == 405


def test_missing_category_returns_404(api: TestClient, manager: dict[str, str]) -> None:
    assert api.get(f"{CATEGORIES}/999", headers=manager).status_code == 404
