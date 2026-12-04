from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient

SUPPLIERS = "/api/v1/suppliers"
FULL_SUPPLIER = {
    "name": "Cong ty TNHH ABC",
    "contact_person": "Nguyen Van B",
    "phone": "0901 234 567",
    "email": "sales@abc.vn",
    "address": "12 Le Loi, District 1, HCMC",
}


@pytest.fixture
def manager(make_user: Callable, login: Callable) -> dict[str, str]:
    make_user("mgr", role="MGR")
    return login("mgr")


@pytest.fixture
def staff(make_user: Callable, login: Callable) -> dict[str, str]:
    make_user("wh", role="WH")
    return login("wh")


def test_manager_creates_supplier(api: TestClient, manager: dict[str, str]) -> None:
    response = api.post(SUPPLIERS, headers=manager, json=FULL_SUPPLIER)

    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "Cong ty TNHH ABC"
    assert body["phone"] == "0901 234 567"
    assert body["status"] == "ACTIVE"


def test_empty_optional_fields_are_stored_as_null(api: TestClient, manager: dict[str, str]) -> None:
    response = api.post(
        SUPPLIERS,
        headers=manager,
        json={"name": "XYZ", "contact_person": "", "phone": " ", "email": "", "address": ""},
    )

    assert response.status_code == 201
    body = response.json()
    assert body["contact_person"] is None
    assert body["phone"] is None
    assert body["email"] is None
    assert body["address"] is None


@pytest.mark.parametrize(
    ("field", "value"),
    [("name", "   "), ("email", "not-an-email"), ("phone", "call me maybe")],
)
def test_invalid_fields_are_rejected(
    api: TestClient, manager: dict[str, str], field: str, value: str
) -> None:
    response = api.post(SUPPLIERS, headers=manager, json={**FULL_SUPPLIER, field: value})

    assert response.status_code == 422
    assert response.json()["error"]["details"][0]["field"] == field


def test_staff_can_read_but_not_change(
    api: TestClient, manager: dict[str, str], staff: dict[str, str]
) -> None:
    api.post(SUPPLIERS, headers=manager, json=FULL_SUPPLIER)

    assert api.get(SUPPLIERS, headers=staff).json()["total"] == 1
    assert api.post(SUPPLIERS, headers=staff, json=FULL_SUPPLIER).status_code == 403


def test_search_matches_name_contact_phone_or_email(
    api: TestClient, manager: dict[str, str]
) -> None:
    api.post(SUPPLIERS, headers=manager, json=FULL_SUPPLIER)
    api.post(SUPPLIERS, headers=manager, json={"name": "Other Co"})

    for term in ["abc", "Nguyen", "234 567", "sales@"]:
        body = api.get(SUPPLIERS, headers=manager, params={"search": term}).json()
        assert body["total"] == 1, term


def test_update_clears_optional_field_but_keeps_name(
    api: TestClient, manager: dict[str, str]
) -> None:
    created = api.post(SUPPLIERS, headers=manager, json=FULL_SUPPLIER).json()

    response = api.patch(
        f"{SUPPLIERS}/{created['id']}", headers=manager, json={"name": None, "phone": None}
    )

    assert response.status_code == 200
    assert response.json()["name"] == "Cong ty TNHH ABC"
    assert response.json()["phone"] is None
    assert response.json()["email"] == "sales@abc.vn"


def test_deactivate_and_activate(api: TestClient, manager: dict[str, str]) -> None:
    created = api.post(SUPPLIERS, headers=manager, json=FULL_SUPPLIER).json()

    deactivated = api.post(f"{SUPPLIERS}/{created['id']}/deactivate", headers=manager)
    active_only = api.get(SUPPLIERS, headers=manager, params={"status": "ACTIVE"}).json()
    activated = api.post(f"{SUPPLIERS}/{created['id']}/activate", headers=manager)

    assert deactivated.json()["status"] == "INACTIVE"
    assert active_only["total"] == 0
    assert activated.json()["status"] == "ACTIVE"


def test_there_is_no_delete_endpoint(api: TestClient, manager: dict[str, str]) -> None:
    created = api.post(SUPPLIERS, headers=manager, json=FULL_SUPPLIER).json()

    assert api.delete(f"{SUPPLIERS}/{created['id']}", headers=manager).status_code == 405


def test_missing_supplier_returns_404(api: TestClient, manager: dict[str, str]) -> None:
    assert api.get(f"{SUPPLIERS}/999", headers=manager).status_code == 404
