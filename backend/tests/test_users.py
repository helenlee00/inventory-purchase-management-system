from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from warehouse_inventory_backend.scripts.create_admin import create_admin

USERS = "/api/v1/users"
NEW_EMPLOYEE = {
    "username": " An.Nguyen ",
    "full_name": "Nguyen Van An",
    "role": "WH",
    "temporary_password": "Temp1234",
}


@pytest.fixture
def admin_headers(make_user: Callable, login: Callable) -> dict[str, str]:
    make_user("alex", role="ADM")
    return login("alex")


def test_admin_creates_employee_with_temporary_password(
    api: TestClient, admin_headers: dict[str, str]
) -> None:
    response = api.post(USERS, headers=admin_headers, json=NEW_EMPLOYEE)

    assert response.status_code == 201
    body = response.json()
    assert body["username"] == "an.nguyen"
    assert body["role"] == "WH"
    assert body["status"] == "ACTIVE"
    assert body["must_change_password"] is True
    assert "password_hash" not in body


def test_duplicate_username_is_rejected(api: TestClient, admin_headers: dict[str, str]) -> None:
    api.post(USERS, headers=admin_headers, json=NEW_EMPLOYEE)

    response = api.post(USERS, headers=admin_headers, json=NEW_EMPLOYEE)

    assert response.status_code == 409
    assert response.json()["error"]["details"] == {"field": "username"}


def test_username_with_space_is_rejected(api: TestClient, admin_headers: dict[str, str]) -> None:
    response = api.post(
        USERS, headers=admin_headers, json={**NEW_EMPLOYEE, "username": "quang huy"}
    )

    assert response.status_code == 422
    assert response.json()["error"]["details"][0]["field"] == "username"


def test_only_user_manage_permission_can_manage_accounts(
    api: TestClient, make_user: Callable, login: Callable
) -> None:
    make_user("wh.staff", role="WH")

    response = api.get(USERS, headers=login("wh.staff"))

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "FORBIDDEN"


def test_list_filters_by_role(
    api: TestClient, admin_headers: dict[str, str], make_user: Callable
) -> None:
    make_user("wh.staff", role="WH")

    body = api.get(USERS, headers=admin_headers, params={"role": "WH"}).json()

    assert body["total"] == 1
    assert body["items"][0]["username"] == "wh.staff"


def test_locking_a_user_rejects_their_existing_token(
    api: TestClient, admin_headers: dict[str, str], make_user: Callable, login: Callable
) -> None:
    employee = make_user("wh.staff", role="WH")
    employee_headers = login("wh.staff")

    locked = api.patch(f"{USERS}/{employee.id}", headers=admin_headers, json={"status": "LOCKED"})

    assert locked.status_code == 200
    assert locked.json()["status"] == "LOCKED"
    assert api.get("/api/v1/auth/me", headers=employee_headers).status_code == 401


def test_admin_cannot_lock_or_demote_themselves(
    api: TestClient, admin_headers: dict[str, str]
) -> None:
    me = api.get("/api/v1/auth/me", headers=admin_headers).json()

    lock_self = api.patch(f"{USERS}/{me['id']}", headers=admin_headers, json={"status": "LOCKED"})
    demote_self = api.patch(f"{USERS}/{me['id']}", headers=admin_headers, json={"role": "WH"})

    assert lock_self.status_code == 400
    assert demote_self.status_code == 400


def test_reset_password_forces_a_change(
    api: TestClient, admin_headers: dict[str, str], make_user: Callable, login: Callable
) -> None:
    employee = make_user("wh.staff", role="WH")

    response = api.post(
        f"{USERS}/{employee.id}/reset-password",
        headers=admin_headers,
        json={"temporary_password": "Reset1234"},
    )

    assert response.status_code == 204
    me = api.get("/api/v1/auth/me", headers=login("wh.staff", "Reset1234")).json()
    assert me["must_change_password"] is True


def test_missing_user_returns_404(api: TestClient, admin_headers: dict[str, str]) -> None:
    assert api.get(f"{USERS}/999", headers=admin_headers).status_code == 404


def test_create_admin_script_rejects_username_with_space(
    session_factory: sessionmaker[Session],
) -> None:
    with session_factory() as db, pytest.raises(ValueError, match="Username must be"):
        create_admin(db, "quang huy", "Quang Huy", "Secret123")


def test_patch_treats_null_as_no_change(
    api: TestClient, admin_headers: dict[str, str], make_user: Callable
) -> None:
    employee = make_user("wh.staff", role="WH")

    response = api.patch(
        f"{USERS}/{employee.id}",
        headers=admin_headers,
        json={"full_name": None, "email": None, "role": "MGR", "status": None},
    )

    assert response.status_code == 200
    assert response.json()["role"] == "MGR"
    assert response.json()["full_name"] == "Wh.Staff"
    assert response.json()["status"] == "ACTIVE"
