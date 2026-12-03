from collections.abc import Callable
from datetime import UTC, datetime, timedelta

import jwt
from fastapi.testclient import TestClient

from warehouse_inventory_backend.core.config import get_settings

LOGIN = "/api/v1/auth/login"
ME = "/api/v1/auth/me"
CHANGE_PASSWORD = "/api/v1/auth/change-password"


def test_login_returns_token_and_user(api: TestClient, make_user: Callable) -> None:
    make_user("alex")

    response = api.post(LOGIN, json={"username": " Alex ", "password": "Secret123"})

    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["expires_in"] == 30 * 60
    assert body["user"]["username"] == "alex"
    assert body["user"]["role"] == "ADM"
    assert body["user"]["permissions"] == ["AUDIT_LOG_VIEW", "USER_MANAGE"]


def test_wrong_password_and_unknown_user_get_the_same_error(
    api: TestClient, make_user: Callable
) -> None:
    make_user("alex")

    wrong_password = api.post(LOGIN, json={"username": "alex", "password": "nope"})
    unknown_user = api.post(LOGIN, json={"username": "ghost", "password": "Secret123"})

    assert wrong_password.status_code == unknown_user.status_code == 401
    assert wrong_password.json() == unknown_user.json()


def test_locked_account_cannot_log_in(api: TestClient, make_user: Callable) -> None:
    make_user("locked", status="LOCKED")

    response = api.post(LOGIN, json={"username": "locked", "password": "Secret123"})

    assert response.status_code == 403


def test_me_requires_a_valid_token(api: TestClient, make_user: Callable, login: Callable) -> None:
    make_user("alex")

    assert api.get(ME).status_code == 401
    assert api.get(ME, headers={"Authorization": "Bearer not-a-token"}).status_code == 401
    assert api.get(ME, headers=login("alex")).json()["username"] == "alex"


def test_expired_token_is_rejected(api: TestClient, make_user: Callable) -> None:
    user = make_user("alex")
    settings = get_settings()
    expired = jwt.encode(
        {"sub": str(user.id), "exp": datetime.now(UTC) - timedelta(seconds=1)},
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )

    response = api.get(ME, headers={"Authorization": f"Bearer {expired}"})

    assert response.status_code == 401


def test_change_password(api: TestClient, make_user: Callable, login: Callable) -> None:
    make_user("alex")
    headers = login("alex")

    wrong_current = api.post(
        CHANGE_PASSWORD,
        headers=headers,
        json={"current_password": "nope", "new_password": "NewPass123"},
    )
    too_short = api.post(
        CHANGE_PASSWORD,
        headers=headers,
        json={"current_password": "Secret123", "new_password": "short"},
    )
    ok = api.post(
        CHANGE_PASSWORD,
        headers=headers,
        json={"current_password": "Secret123", "new_password": "NewPass123"},
    )

    assert wrong_current.status_code == 400
    assert wrong_current.json()["error"]["details"] == {"field": "current_password"}
    assert too_short.status_code == 422
    assert ok.status_code == 204
    assert api.post(LOGIN, json={"username": "alex", "password": "NewPass123"}).status_code == 200


def test_temporary_password_must_be_changed_first(
    api: TestClient, make_user: Callable, login: Callable
) -> None:
    make_user("newbie", password="Temp1234", must_change_password=True)
    headers = login("newbie", "Temp1234")

    blocked = api.get("/api/v1/users", headers=headers)
    me = api.get(ME, headers=headers)

    assert blocked.status_code == 403
    assert blocked.json()["error"]["code"] == "PASSWORD_CHANGE_REQUIRED"
    assert me.status_code == 200
    assert me.json()["must_change_password"] is True
