"""'Forgot password' on the login page: an administrator sets a temporary password."""

from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient

FORGOT = "/api/v1/auth/forgot-password"
REQUESTS = "/api/v1/password-reset-requests"


@pytest.fixture
def admin(make_user: Callable, login: Callable) -> dict[str, str]:
    make_user("admin", role="ADM")
    return login("admin")


@pytest.fixture
def staff(make_user: Callable) -> None:
    make_user("an", password="OldPass123", role="WH")


def _forgot(api: TestClient, username: str, note: str | None = None):
    response = api.post(FORGOT, json={"username": username, "note": note})
    assert response.status_code == 202, response.text
    return response.json()


def _pending(api: TestClient, admin: dict[str, str]) -> list[dict[str, Any]]:
    response = api.get(REQUESTS, headers=admin, params={"status": "PENDING"})
    assert response.status_code == 200, response.text
    return response.json()["items"]


# ---- asking -------------------------------------------------------------------------
def test_asking_creates_a_waiting_request(
    api: TestClient, admin: dict[str, str], staff: None
) -> None:
    _forgot(api, "  AN ", note="Call me: 0901 234 567")

    [request] = _pending(api, admin)
    assert request["username"] == "an"
    assert request["full_name"] == "An"
    assert request["role"] == "WH"
    assert request["user_status"] == "ACTIVE"
    assert request["status"] == "PENDING"
    assert request["note"] == "Call me: 0901 234 567"
    assert request["resolved_by"] is None


def test_the_answer_does_not_tell_whether_the_user_exists(
    api: TestClient, admin: dict[str, str], staff: None
) -> None:
    known = _forgot(api, "an")
    unknown = _forgot(api, "nobody")

    assert known == unknown
    assert [r["username"] for r in _pending(api, admin)] == ["an"]


def test_asking_twice_keeps_one_request_with_the_latest_note(
    api: TestClient, admin: dict[str, str], staff: None
) -> None:
    _forgot(api, "an", note="Zalo 0901")
    _forgot(api, "an")
    _forgot(api, "an", note="Phone 0902")

    [request] = _pending(api, admin)
    assert request["note"] == "Phone 0902"


def test_administrators_cannot_ask(api: TestClient, admin: dict[str, str]) -> None:
    _forgot(api, "admin")

    assert _pending(api, admin) == []


def test_a_manager_can_ask(api: TestClient, admin: dict[str, str], make_user: Callable) -> None:
    make_user("mgr", role="MGR")

    _forgot(api, "mgr")

    assert [r["role"] for r in _pending(api, admin)] == ["MGR"]


@pytest.mark.parametrize(
    "body", [{"username": ""}, {"username": "an", "note": "x" * 201}, {"note": "hi"}]
)
def test_bad_requests_are_refused(api: TestClient, body: dict[str, Any]) -> None:
    assert api.post(FORGOT, json=body).status_code == 422


# ---- handling -----------------------------------------------------------------------
def test_resolving_sets_a_temporary_password(
    api: TestClient, admin: dict[str, str], staff: None, login: Callable
) -> None:
    _forgot(api, "an")
    [request] = _pending(api, admin)

    response = api.post(
        f"{REQUESTS}/{request['id']}/resolve",
        headers=admin,
        json={"temporary_password": "Temp12345"},
    )

    assert response.status_code == 200, response.text
    assert response.json()["status"] == "RESOLVED"
    assert response.json()["resolved_by_name"] == "Admin"
    assert response.json()["resolved_at"] is not None
    assert _pending(api, admin) == []
    login("an", "Temp12345")  # the old password no longer works, the new one does
    old = api.post("/api/v1/auth/login", json={"username": "an", "password": "OldPass123"})
    assert old.status_code == 401
    me = api.post("/api/v1/auth/login", json={"username": "an", "password": "Temp12345"})
    assert me.json()["user"]["must_change_password"] is True


def test_resetting_from_users_also_resolves_the_request(
    api: TestClient, admin: dict[str, str], staff: None
) -> None:
    _forgot(api, "an")
    [request] = _pending(api, admin)

    api.post(
        f"/api/v1/users/{request['user_id']}/reset-password",
        headers=admin,
        json={"temporary_password": "Temp12345"},
    )

    assert _pending(api, admin) == []
    [done] = api.get(REQUESTS, headers=admin, params={"status": "RESOLVED"}).json()["items"]
    assert done["id"] == request["id"]


def test_rejecting_drops_the_request_and_keeps_the_password(
    api: TestClient, admin: dict[str, str], staff: None, login: Callable
) -> None:
    _forgot(api, "an")
    [request] = _pending(api, admin)

    response = api.post(f"{REQUESTS}/{request['id']}/reject", headers=admin)

    assert response.status_code == 200, response.text
    assert response.json()["status"] == "REJECTED"
    assert _pending(api, admin) == []
    login("an", "OldPass123")


def test_a_handled_request_cannot_be_handled_again(
    api: TestClient, admin: dict[str, str], staff: None
) -> None:
    _forgot(api, "an")
    [request] = _pending(api, admin)
    api.post(f"{REQUESTS}/{request['id']}/reject", headers=admin)

    again = api.post(
        f"{REQUESTS}/{request['id']}/resolve",
        headers=admin,
        json={"temporary_password": "Temp12345"},
    )

    assert again.status_code == 409
    assert again.json()["error"]["code"] == "RESET_REQUEST_NOT_PENDING"
    assert api.post(f"{REQUESTS}/9999/reject", headers=admin).status_code == 404


def test_asking_again_after_a_handled_request_creates_a_new_one(
    api: TestClient, admin: dict[str, str], staff: None
) -> None:
    _forgot(api, "an")
    [first] = _pending(api, admin)
    api.post(f"{REQUESTS}/{first['id']}/reject", headers=admin)

    _forgot(api, "an")

    [second] = _pending(api, admin)
    assert second["id"] != first["id"]
    assert api.get(REQUESTS, headers=admin).json()["total"] == 2


def test_a_short_temporary_password_is_refused(
    api: TestClient, admin: dict[str, str], staff: None
) -> None:
    _forgot(api, "an")
    [request] = _pending(api, admin)

    response = api.post(
        f"{REQUESTS}/{request['id']}/resolve", headers=admin, json={"temporary_password": "short"}
    )

    assert response.status_code == 422


def test_only_administrators_see_and_handle_requests(
    api: TestClient, staff: None, make_user: Callable, login: Callable
) -> None:
    make_user("mgr", role="MGR")
    manager = login("mgr")

    assert api.get(REQUESTS, headers=manager).status_code == 403
    assert api.post(f"{REQUESTS}/1/reject", headers=manager).status_code == 403
    assert api.get(REQUESTS).status_code == 401


def test_requests_are_in_the_audit_log(api: TestClient, admin: dict[str, str], staff: None) -> None:
    _forgot(api, "an")
    [request] = _pending(api, admin)
    api.post(
        f"{REQUESTS}/{request['id']}/resolve",
        headers=admin,
        json={"temporary_password": "Temp12345"},
    )

    logs = api.get(
        "/api/v1/audit-logs", headers=admin, params={"entity_type": "PASSWORD_RESET_REQUEST"}
    ).json()["items"]

    assert [(log["action"], log["entity_label"], log["actor_name"]) for log in logs] == [
        ("COMPLETE", "an", "Admin"),
        ("CREATE", "an", None),
    ]
