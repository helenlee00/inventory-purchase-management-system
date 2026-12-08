"""Goods issue approval: a sale is confirmed by warehouse staff; every other type is
submitted by warehouse staff, then approved (stock taken out) or rejected (final, stock
unchanged) by a manager."""

from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient

ISSUES = "/api/v1/stock-issues"


@pytest.fixture
def staff(make_user: Callable, login: Callable) -> dict[str, str]:
    make_user("wh", role="WH")
    return login("wh")


@pytest.fixture
def manager(make_user: Callable, login: Callable) -> dict[str, str]:
    make_user("mgr", role="MGR")
    return login("mgr")


@pytest.fixture
def admin(make_user: Callable, login: Callable) -> dict[str, str]:
    make_user("adm", role="ADM")
    return login("adm")


@pytest.fixture
def products(api: TestClient, staff: dict[str, str], manager: dict[str, str]) -> dict[str, int]:
    """24 COCA and 12 PEPSI in stock."""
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
                {"product_id": ids["COCA"], "quantity": 24, "unit_price": 8500},
                {"product_id": ids["PEPSI"], "quantity": 12, "unit_price": 8000},
            ],
        },
    )
    api.post(f"/api/v1/goods-receipts/{receipt.json()['id']}/confirm", headers=staff)
    return ids


def _new_issue(
    api: TestClient,
    staff: dict[str, str],
    lines: dict[int, float],
    issue_type: str = "DAMAGED_EXPIRED",
) -> dict[str, Any]:
    body: dict[str, Any] = {
        "issue_type": issue_type,
        "lines": [{"product_id": pid, "quantity": qty} for pid, qty in lines.items()],
    }
    if issue_type != "SALE":
        body["reason"] = "Dented cans"
    response = api.post(ISSUES, headers=staff, json=body)
    assert response.status_code == 201, response.text
    return response.json()


def _pending(
    api: TestClient,
    staff: dict[str, str],
    attach_photo: Callable,
    lines: dict[int, float],
    issue_type: str = "DAMAGED_EXPIRED",
) -> dict[str, Any]:
    issue = _new_issue(api, staff, lines, issue_type)
    attach_photo(issue["id"], staff)
    response = api.post(f"{ISSUES}/{issue['id']}/submit", headers=staff)
    assert response.status_code == 200, response.text
    return response.json()


@pytest.fixture
def pending(
    api: TestClient, staff: dict[str, str], attach_photo: Callable, products: dict[str, int]
) -> dict[str, Any]:
    """Damaged goods waiting for a manager: 4 COCA and 2 PEPSI."""
    return _pending(api, staff, attach_photo, {products["COCA"]: 4, products["PEPSI"]: 2})


def _stock(api: TestClient, headers: dict[str, str], product_id: int) -> float:
    return api.get(f"/api/v1/inventory/{product_id}", headers=headers).json()["quantity"]


def _error(response) -> dict[str, Any]:
    return response.json()["error"]


def _issue_movements(api: TestClient, headers: dict[str, str]) -> list[dict[str, Any]]:
    return api.get(
        "/api/v1/inventory/movements", headers=headers, params={"movement_type": "ISSUE"}
    ).json()["items"]


def _reject(api: TestClient, issue_id: int, headers: dict[str, str], reason: Any = "Not damaged"):
    return api.post(f"{ISSUES}/{issue_id}/reject", headers=headers, json={"reason": reason})


# ---- which way each type goes ----------------------------------------------------------
@pytest.mark.parametrize("issue_type", ["DAMAGED_EXPIRED", "INTERNAL_USE", "OTHER"])
def test_an_issue_that_is_not_a_sale_cannot_be_confirmed_directly(
    api: TestClient,
    staff: dict[str, str],
    attach_photo: Callable,
    products: dict[str, int],
    issue_type: str,
) -> None:
    issue = _new_issue(api, staff, {products["COCA"]: 4}, issue_type)
    attach_photo(issue["id"], staff)

    response = api.post(f"{ISSUES}/{issue['id']}/confirm", headers=staff)

    assert response.status_code == 400
    assert _error(response)["code"] == "APPROVAL_REQUIRED"
    assert api.get(f"{ISSUES}/{issue['id']}", headers=staff).json()["status"] == "DRAFT"
    assert _stock(api, staff, products["COCA"]) == 24


def test_a_sale_is_not_sent_for_approval(
    api: TestClient, staff: dict[str, str], products: dict[str, int]
) -> None:
    sale = _new_issue(api, staff, {products["COCA"]: 4}, "SALE")

    response = api.post(f"{ISSUES}/{sale['id']}/submit", headers=staff)

    assert response.status_code == 400
    assert _error(response)["code"] == "SALE_NEEDS_NO_APPROVAL"
    confirmed = api.post(f"{ISSUES}/{sale['id']}/confirm", headers=staff)
    assert confirmed.json()["status"] == "CONFIRMED"
    assert _stock(api, staff, products["COCA"]) == 20


# ---- submit ------------------------------------------------------------------------------
def test_submit_waits_for_a_manager_without_touching_stock(
    api: TestClient, staff: dict[str, str], pending: dict[str, Any], products: dict[str, int]
) -> None:
    assert pending["status"] == "PENDING_APPROVAL"
    assert pending["submitted_at"] is not None
    assert pending["approved_by"] is None and pending["rejected_by"] is None
    assert pending["confirmed_by"] is None
    assert _stock(api, staff, products["COCA"]) == 24
    assert _issue_movements(api, staff) == []


def test_a_pending_issue_is_locked_for_warehouse_staff(
    api: TestClient, staff: dict[str, str], pending: dict[str, Any]
) -> None:
    url = f"{ISSUES}/{pending['id']}"

    responses = [
        api.patch(url, headers=staff, json={"note": "changed"}),
        api.post(f"{url}/submit", headers=staff),
        api.post(f"{url}/confirm", headers=staff),
        api.post(f"{url}/cancel", headers=staff),
    ]

    for response in responses:
        assert response.status_code == 409
        assert _error(response)["code"] == "ISSUE_NOT_DRAFT"


def test_pending_issues_can_be_listed_and_are_counted_on_the_dashboard(
    api: TestClient,
    staff: dict[str, str],
    manager: dict[str, str],
    pending: dict[str, Any],
    products: dict[str, int],
) -> None:
    _new_issue(api, staff, {products["COCA"]: 1})  # a draft: not pending yet

    listed = api.get(ISSUES, headers=manager, params={"status": "PENDING_APPROVAL"}).json()

    assert [issue["id"] for issue in listed["items"]] == [pending["id"]]
    summary = api.get("/api/v1/dashboard/summary", headers=manager).json()
    assert (summary["pending_approval_issues"], summary["draft_issues"]) == (1, 1)


# ---- approve -----------------------------------------------------------------------------
def test_approve_takes_stock_out_and_records_who_approved(
    api: TestClient,
    staff: dict[str, str],
    manager: dict[str, str],
    pending: dict[str, Any],
    products: dict[str, int],
) -> None:
    response = api.post(f"{ISSUES}/{pending['id']}/approve", headers=manager)

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "APPROVED"
    assert body["approved_by_name"] == "Mgr"
    assert body["approved_by"] is not None and body["approved_at"] is not None
    assert body["approved_by"] != body["created_by"]
    assert _stock(api, staff, products["COCA"]) == 20
    assert _stock(api, staff, products["PEPSI"]) == 10
    movements = _issue_movements(api, staff)
    assert {(m["sku"], m["quantity_change"]) for m in movements} == {("COCA", -4), ("PEPSI", -2)}
    assert {(m["document_id"], m["note"]) for m in movements} == {(pending["id"], pending["code"])}


def test_stock_is_taken_out_only_once(
    api: TestClient,
    staff: dict[str, str],
    manager: dict[str, str],
    pending: dict[str, Any],
    products: dict[str, int],
) -> None:
    url = f"{ISSUES}/{pending['id']}"
    api.post(f"{url}/approve", headers=manager)

    again = api.post(f"{url}/approve", headers=manager)
    rejected = _reject(api, pending["id"], manager)

    for response in (again, rejected):
        assert response.status_code == 409
        assert _error(response)["code"] == "ISSUE_NOT_PENDING"
        assert _error(response)["details"] == {"status": "APPROVED"}
    assert _stock(api, staff, products["COCA"]) == 20


def test_approve_rechecks_the_stock_all_or_nothing(
    api: TestClient,
    staff: dict[str, str],
    manager: dict[str, str],
    attach_photo: Callable,
    products: dict[str, int],
) -> None:
    """Stock is checked when the manager approves, not when the issue was submitted."""
    first = _pending(api, staff, attach_photo, {products["PEPSI"]: 1, products["COCA"]: 20})
    second = _pending(api, staff, attach_photo, {products["PEPSI"]: 1, products["COCA"]: 20})
    api.post(f"{ISSUES}/{first['id']}/approve", headers=manager)

    response = api.post(f"{ISSUES}/{second['id']}/approve", headers=manager)

    assert response.status_code == 409
    error = _error(response)
    assert error["code"] == "INSUFFICIENT_STOCK"
    assert error["message"] == "Not enough stock for COCA: 4 available, 20 requested"
    assert error["details"]["field"] == "lines.1.quantity"
    detail = api.get(f"{ISSUES}/{second['id']}", headers=manager).json()
    assert detail["status"] == "PENDING_APPROVAL"  # the manager can still reject it
    assert detail["approved_by"] is None
    assert _stock(api, staff, products["PEPSI"]) == 11  # its first line was not taken out
    assert _reject(api, second["id"], manager).json()["status"] == "REJECTED"


def test_approve_rechecks_products(
    api: TestClient,
    staff: dict[str, str],
    manager: dict[str, str],
    pending: dict[str, Any],
    products: dict[str, int],
) -> None:
    api.post(f"/api/v1/products/{products['PEPSI']}/deactivate", headers=manager)

    response = api.post(f"{ISSUES}/{pending['id']}/approve", headers=manager)

    assert response.status_code == 400
    assert _error(response)["details"] == {"field": "lines.1.product_id"}
    assert _stock(api, staff, products["COCA"]) == 24


def test_a_draft_cannot_be_approved_or_rejected(
    api: TestClient, staff: dict[str, str], manager: dict[str, str], products: dict[str, int]
) -> None:
    draft = _new_issue(api, staff, {products["COCA"]: 4})

    approved = api.post(f"{ISSUES}/{draft['id']}/approve", headers=manager)
    rejected = _reject(api, draft["id"], manager)

    for response in (approved, rejected):
        assert response.status_code == 409
        assert _error(response) == {
            "code": "ISSUE_NOT_PENDING",
            "message": "Only an issue waiting for approval can be approved or rejected",
            "details": {"status": "DRAFT"},
        }


# ---- reject ------------------------------------------------------------------------------
def test_reject_is_final_and_never_touches_stock(
    api: TestClient,
    staff: dict[str, str],
    manager: dict[str, str],
    pending: dict[str, Any],
    products: dict[str, int],
) -> None:
    url = f"{ISSUES}/{pending['id']}"

    response = _reject(api, pending["id"], manager, "  The cans are fine, put them back  ")

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "REJECTED"
    assert body["rejection_reason"] == "The cans are fine, put them back"
    assert body["rejected_by"] is not None and body["rejected_at"] is not None
    assert body["rejected_by_name"] == "Mgr"
    assert body["approved_by"] is None
    assert _stock(api, staff, products["COCA"]) == 24
    assert _issue_movements(api, staff) == []
    # Final: nothing can happen to it any more.
    assert _error(api.post(f"{url}/approve", headers=manager))["code"] == "ISSUE_NOT_PENDING"
    assert _error(_reject(api, pending["id"], manager))["code"] == "ISSUE_NOT_PENDING"
    assert _error(api.post(f"{url}/submit", headers=staff))["code"] == "ISSUE_NOT_DRAFT"
    assert _error(api.patch(url, headers=staff, json={"note": "x"}))["code"] == "ISSUE_NOT_DRAFT"


@pytest.mark.parametrize("reason", [None, "", "  ", "no", "x" * 301])
def test_reject_needs_a_reason(
    api: TestClient, manager: dict[str, str], pending: dict[str, Any], reason: Any
) -> None:
    response = _reject(api, pending["id"], manager, reason)

    assert response.status_code == 422
    assert api.get(f"{ISSUES}/{pending['id']}", headers=manager).json()["status"] == (
        "PENDING_APPROVAL"
    )


def test_reject_without_a_body_is_refused(
    api: TestClient, manager: dict[str, str], pending: dict[str, Any]
) -> None:
    assert api.post(f"{ISSUES}/{pending['id']}/reject", headers=manager).status_code == 422


# ---- who may do what ---------------------------------------------------------------------
def test_warehouse_staff_cannot_approve_or_reject(
    api: TestClient, staff: dict[str, str], pending: dict[str, Any], products: dict[str, int]
) -> None:
    assert api.post(f"{ISSUES}/{pending['id']}/approve", headers=staff).status_code == 403
    assert _reject(api, pending["id"], staff).status_code == 403
    assert _stock(api, staff, products["COCA"]) == 24


def test_a_manager_cannot_create_or_submit_issues(
    api: TestClient, staff: dict[str, str], manager: dict[str, str], products: dict[str, int]
) -> None:
    body = {
        "issue_type": "DAMAGED_EXPIRED",
        "reason": "Dented cans",
        "lines": [{"product_id": products["COCA"], "quantity": 1}],
    }
    draft = _new_issue(api, staff, {products["COCA"]: 1})

    assert api.post(ISSUES, headers=manager, json=body).status_code == 403
    assert api.post(f"{ISSUES}/{draft['id']}/submit", headers=manager).status_code == 403


def test_the_admin_cannot_approve(
    api: TestClient, admin: dict[str, str], pending: dict[str, Any]
) -> None:
    assert api.post(f"{ISSUES}/{pending['id']}/approve", headers=admin).status_code == 403
    assert _reject(api, pending["id"], admin).status_code == 403


def test_approving_a_missing_issue_returns_404(api: TestClient, manager: dict[str, str]) -> None:
    assert api.post(f"{ISSUES}/999/approve", headers=manager).status_code == 404
    assert _reject(api, 999, manager).status_code == 404


# ---- audit log ---------------------------------------------------------------------------
def test_reject_is_in_the_audit_log_with_its_reason(
    api: TestClient,
    admin: dict[str, str],
    manager: dict[str, str],
    pending: dict[str, Any],
) -> None:
    _reject(api, pending["id"], manager, "Not damaged")

    logs = api.get(
        "/api/v1/audit-logs",
        headers=admin,
        params={"entity_type": "STOCK_ISSUE", "entity_id": pending["id"]},
    ).json()["items"]

    assert [(log["action"], log["reason"]) for log in logs[:2]] == [
        ("REJECT", "Not damaged"),
        ("SUBMIT", "Dented cans"),
    ]
    assert logs[0]["changes"]["status"] == {"old": "PENDING_APPROVAL", "new": "REJECTED"}
    assert logs[0]["changes"]["rejection_reason"] == {"old": None, "new": "Not damaged"}
    assert not any(key.startswith("stock.") for key in logs[0]["changes"])
