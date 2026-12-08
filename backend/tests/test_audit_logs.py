import json
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient

LOGS = "/api/v1/audit-logs"


@pytest.fixture
def admin(make_user: Callable, login: Callable) -> dict[str, str]:
    make_user("admin", role="ADM")
    return login("admin")


@pytest.fixture
def manager(make_user: Callable, login: Callable) -> dict[str, str]:
    make_user("mgr", role="MGR")
    return login("mgr")


@pytest.fixture
def staff(make_user: Callable, login: Callable) -> dict[str, str]:
    make_user("wh", role="WH")
    return login("wh")


@pytest.fixture
def coca(api: TestClient, manager: dict[str, str]) -> dict[str, Any]:
    category = api.post("/api/v1/categories", headers=manager, json={"name": "Beverages"})
    product = api.post(
        "/api/v1/products",
        headers=manager,
        json={
            "sku": "COCA",
            "name": "Coca",
            "category_id": category.json()["id"],
            "base_unit": "can",
        },
    )
    return product.json()


def _logs(api: TestClient, admin: dict[str, str], **params: Any) -> list[dict[str, Any]]:
    response = api.get(LOGS, headers=admin, params=params)
    assert response.status_code == 200, response.text
    return response.json()["items"]


def _receive(
    api: TestClient, staff: dict[str, str], manager: dict[str, str], product_id: int
) -> int:
    """Put 24 units in stock with a confirmed receipt; return the receipt id."""
    supplier = api.post("/api/v1/suppliers", headers=manager, json={"name": "ABC Trading"})
    receipt = api.post(
        "/api/v1/goods-receipts",
        headers=staff,
        json={
            "supplier_id": supplier.json()["id"],
            "lines": [{"product_id": product_id, "quantity": 24, "unit_price": 8500}],
        },
    ).json()
    api.post(f"/api/v1/goods-receipts/{receipt['id']}/confirm", headers=staff)
    return receipt["id"]


# --- what is logged ---------------------------------------------------------------------


def test_master_data_changes_are_logged(
    api: TestClient, admin: dict[str, str], manager: dict[str, str]
) -> None:
    category = api.post("/api/v1/categories", headers=manager, json={"name": "Drinks"}).json()
    url = f"/api/v1/categories/{category['id']}"
    api.patch(url, headers=manager, json={"name": "Beverages"})
    api.post(f"{url}/deactivate", headers=manager)

    logs = _logs(api, admin, entity_type="CATEGORY")

    assert [log["action"] for log in logs] == ["DEACTIVATE", "UPDATE", "CREATE"]  # newest first
    assert {log["actor_name"] for log in logs} == {"Mgr"}
    assert {log["entity_id"] for log in logs} == {category["id"]}
    # The label is the name at the time of the action.
    assert [log["entity_label"] for log in logs] == ["Beverages", "Beverages", "Drinks"]
    assert logs[0]["changes"] == {"status": {"old": "ACTIVE", "new": "INACTIVE"}}
    assert logs[1]["changes"] == {"name": {"old": "Drinks", "new": "Beverages"}}
    assert logs[2]["changes"]["name"] == {"old": None, "new": "Drinks"}


def test_saving_without_changes_is_not_logged(
    api: TestClient, admin: dict[str, str], manager: dict[str, str], coca: dict[str, Any]
) -> None:
    api.patch(f"/api/v1/products/{coca['id']}", headers=manager, json={"name": "Coca"})

    assert [log["action"] for log in _logs(api, admin, entity_type="PRODUCT")] == ["CREATE"]


def test_related_records_are_shown_by_name(
    api: TestClient, admin: dict[str, str], manager: dict[str, str], coca: dict[str, Any]
) -> None:
    snacks = api.post("/api/v1/categories", headers=manager, json={"name": "Snacks"}).json()

    api.patch(f"/api/v1/products/{coca['id']}", headers=manager, json={"category_id": snacks["id"]})

    update = _logs(api, admin, entity_type="PRODUCT", action="UPDATE")[0]
    assert update["changes"] == {"category": {"old": "Beverages", "new": "Snacks"}}


def test_user_actions_are_logged_without_passwords(
    api: TestClient, admin: dict[str, str], login: Callable
) -> None:
    created = api.post(
        "/api/v1/users",
        headers=admin,
        json={
            "username": "an.nguyen",
            "full_name": "An Nguyen",
            "role": "WH",
            "temporary_password": "Temp-Pass-111",
        },
    ).json()
    api.post(
        f"/api/v1/users/{created['id']}/reset-password",
        headers=admin,
        json={"temporary_password": "Temp-Pass-222"},
    )
    api.post(
        "/api/v1/auth/change-password",
        headers=login("an.nguyen", "Temp-Pass-222"),
        json={"current_password": "Temp-Pass-222", "new_password": "My-Own-Pass-333"},
    )

    logs = _logs(api, admin, entity_type="USER")

    assert [(log["action"], log["actor_name"]) for log in logs] == [
        ("CHANGE_PASSWORD", "An Nguyen"),
        ("RESET_PASSWORD", "Admin"),
        ("CREATE", "Admin"),
    ]
    assert logs[2]["changes"]["role"] == {"old": None, "new": "WH"}
    text = json.dumps(logs)
    assert "password_hash" not in text
    assert "Pass-" not in text  # no password, in any form


def test_confirmed_receipt_logs_stock_before_and_after(
    api: TestClient,
    admin: dict[str, str],
    manager: dict[str, str],
    staff: dict[str, str],
    coca: dict[str, Any],
) -> None:
    receipt_id = _receive(api, staff, manager, coca["id"])

    logs = _logs(api, admin, entity_type="GOODS_RECEIPT")

    assert [log["action"] for log in logs] == ["CONFIRM", "CREATE"]
    confirm = logs[0]
    assert confirm["entity_label"] == f"GR-{receipt_id:06d}"
    assert confirm["actor_name"] == "Wh"
    assert confirm["changes"]["status"] == {"old": "DRAFT", "new": "CONFIRMED"}
    assert confirm["changes"]["stock.COCA"] == {"old": 0, "new": 24}
    assert logs[1]["changes"]["lines"] == {"old": [], "new": [{"sku": "COCA", "quantity": 24}]}


def test_stock_issue_logs_carry_the_reason(
    api: TestClient,
    admin: dict[str, str],
    manager: dict[str, str],
    staff: dict[str, str],
    coca: dict[str, Any],
    attach_photo: Callable,
) -> None:
    _receive(api, staff, manager, coca["id"])
    issue = api.post(
        "/api/v1/stock-issues",
        headers=staff,
        json={
            "issue_type": "DAMAGED_EXPIRED",
            "reason": "Dented cans",
            "lines": [{"product_id": coca["id"], "quantity": 4}],
        },
    ).json()
    attach_photo(issue["id"], staff)  # required before it is submitted
    api.post(f"/api/v1/stock-issues/{issue['id']}/submit", headers=staff)
    api.post(f"/api/v1/stock-issues/{issue['id']}/approve", headers=manager)

    logs = _logs(api, admin, entity_type="STOCK_ISSUE")

    assert [(log["action"], log["reason"]) for log in logs] == [
        ("APPROVE", "Dented cans"),
        ("SUBMIT", "Dented cans"),
        ("UPDATE", "Dented cans"),
        ("CREATE", "Dented cans"),
    ]
    assert logs[0]["changes"]["stock.COCA"] == {"old": 24, "new": 20}
    assert logs[0]["changes"]["status"] == {"old": "PENDING_APPROVAL", "new": "APPROVED"}
    assert logs[0]["actor_id"] != logs[1]["actor_id"]  # approved by the manager


def test_failed_action_leaves_no_log(
    api: TestClient,
    admin: dict[str, str],
    manager: dict[str, str],
    staff: dict[str, str],
    coca: dict[str, Any],
) -> None:
    """The log is saved in the same transaction as the change: no change, no log."""
    issue = api.post(
        "/api/v1/stock-issues",
        headers=staff,
        json={"issue_type": "SALE", "lines": [{"product_id": coca["id"], "quantity": 1}]},
    ).json()

    confirm = api.post(f"/api/v1/stock-issues/{issue['id']}/confirm", headers=staff)

    assert confirm.status_code == 409  # nothing in stock
    assert [log["action"] for log in _logs(api, admin, entity_type="STOCK_ISSUE")] == ["CREATE"]


# --- reading ----------------------------------------------------------------------------


def test_filters(
    api: TestClient, admin: dict[str, str], manager: dict[str, str], coca: dict[str, Any]
) -> None:
    api.post(f"/api/v1/products/{coca['id']}/deactivate", headers=manager)
    tomorrow = (datetime.now(UTC) + timedelta(days=1)).isoformat()

    def actions(**params: Any) -> list[str]:
        return [log["action"] for log in _logs(api, admin, **params)]

    assert actions(search="coca") == ["DEACTIVATE", "CREATE"]
    assert actions(action="DEACTIVATE") == ["DEACTIVATE"]
    assert actions(entity_type="product", entity_id=coca["id"]) == ["DEACTIVATE", "CREATE"]
    assert actions(date_from=tomorrow) == []
    assert len(actions(date_to=tomorrow)) == 3  # category + product created, product deactivated


def test_only_admin_can_read(
    api: TestClient, manager: dict[str, str], staff: dict[str, str]
) -> None:
    assert api.get(LOGS, headers=manager).status_code == 403
    assert api.get(LOGS, headers=staff).status_code == 403


def test_logs_cannot_be_changed_through_the_api(api: TestClient, admin: dict[str, str]) -> None:
    """NFR-015."""
    assert api.post(LOGS, headers=admin, json={}).status_code == 405
    assert api.put(LOGS, headers=admin, json={}).status_code == 405
    assert api.delete(LOGS, headers=admin).status_code == 405
