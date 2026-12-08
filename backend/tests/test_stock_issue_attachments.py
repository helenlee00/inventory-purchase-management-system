"""Evidence photos of stock issues: required before an issue that is not a sale is
submitted for approval, optional on a sale."""

from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.conftest import TINY_PNG
from warehouse_inventory_backend.modules.stock_issues.service import (
    MAX_ATTACHMENT_BYTES,
    MAX_ATTACHMENTS,
    _safe_file_name,
)

ISSUES = "/api/v1/stock-issues"
JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 16
WEBP = b"RIFF\x10\x00\x00\x00WEBPVP8 " + b"\x00" * 8


@pytest.fixture
def staff(make_user: Callable, login: Callable) -> dict[str, str]:
    make_user("wh", role="WH")
    return login("wh")


@pytest.fixture
def manager(make_user: Callable, login: Callable) -> dict[str, str]:
    make_user("mgr", role="MGR")
    return login("mgr")


@pytest.fixture
def coca(api: TestClient, staff: dict[str, str], manager: dict[str, str]) -> int:
    """One product with 10 in stock."""
    supplier = api.post("/api/v1/suppliers", headers=manager, json={"name": "ABC Trading"})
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
    ).json()
    receipt = api.post(
        "/api/v1/goods-receipts",
        headers=staff,
        json={
            "supplier_id": supplier.json()["id"],
            "lines": [{"product_id": product["id"], "quantity": 10, "unit_price": 1}],
        },
    ).json()
    api.post(f"/api/v1/goods-receipts/{receipt['id']}/confirm", headers=staff)
    return product["id"]


def _new_issue(
    api: TestClient, staff: dict[str, str], coca: int, issue_type: str = "DAMAGED_EXPIRED"
) -> dict[str, Any]:
    body = {"issue_type": issue_type, "lines": [{"product_id": coca, "quantity": 2}]}
    if issue_type != "SALE":
        body["reason"] = "Dented cans"
    response = api.post(ISSUES, headers=staff, json=body)
    assert response.status_code == 201, response.text
    return response.json()


@pytest.fixture
def draft(api: TestClient, staff: dict[str, str], coca: int) -> dict[str, Any]:
    """A draft issue of damaged goods (a photo is required to submit it)."""
    return _new_issue(api, staff, coca)


def _upload(
    api: TestClient,
    issue_id: int,
    headers: dict[str, str],
    data: bytes = TINY_PNG,
    name: str = "goods.png",
    content_type: str = "image/png",
    caption: str | None = None,
):
    return api.post(
        f"{ISSUES}/{issue_id}/attachments",
        headers=headers,
        files={"file": (name, data, content_type)},
        data={"caption": caption} if caption is not None else None,
    )


def _error(response) -> dict[str, Any]:
    return response.json()["error"]


def _stock(api: TestClient, headers: dict[str, str], product_id: int) -> float:
    return api.get(f"/api/v1/inventory/{product_id}", headers=headers).json()["quantity"]


# ---- upload, list, download ---------------------------------------------------------
def test_upload_returns_the_photo_and_the_issue_lists_it(
    api: TestClient, staff: dict[str, str], draft: dict[str, Any]
) -> None:
    response = _upload(api, draft["id"], staff, caption="  Dented, shelf B  ")

    assert response.status_code == 201, response.text
    photo = response.json()
    assert photo["file_name"] == "goods.png"
    assert photo["content_type"] == "image/png"
    assert photo["size_bytes"] == len(TINY_PNG)
    assert photo["caption"] == "Dented, shelf B"
    assert photo["uploaded_by_name"] == "Wh"
    assert "data" not in photo

    issue = api.get(f"{ISSUES}/{draft['id']}", headers=staff).json()
    assert [a["id"] for a in issue["attachments"]] == [photo["id"]]
    listed = api.get(ISSUES, headers=staff).json()["items"]
    assert [a["id"] for a in listed[0]["attachments"]] == [photo["id"]]


def test_download_returns_the_bytes_with_safe_headers(
    api: TestClient, staff: dict[str, str], manager: dict[str, str], draft: dict[str, Any]
) -> None:
    photo = _upload(api, draft["id"], staff, name="hàng hỏng.png").json()

    response = api.get(f"{ISSUES}/{draft['id']}/attachments/{photo['id']}", headers=manager)

    assert response.status_code == 200
    assert response.content == TINY_PNG
    assert response.headers["content-type"] == "image/png"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["content-disposition"].startswith("inline; filename*=UTF-8''")
    assert "h%C3%A0ng%20h%E1%BB%8Fng.png" in response.headers["content-disposition"]


def test_the_type_comes_from_the_bytes_not_from_the_name(
    api: TestClient, staff: dict[str, str], draft: dict[str, Any]
) -> None:
    as_jpeg = _upload(api, draft["id"], staff, data=JPEG, name="a.png").json()
    as_webp = _upload(api, draft["id"], staff, data=WEBP, name="b.png").json()
    png_named_jpg = _upload(api, draft["id"], staff, name="c.jpg", content_type="image/jpeg").json()

    assert as_jpeg["content_type"] == "image/jpeg"
    assert as_webp["content_type"] == "image/webp"
    assert png_named_jpg["content_type"] == "image/png"


@pytest.mark.parametrize(
    ("data", "message"),
    [
        (b"", "empty"),
        (b"<svg xmlns='http://www.w3.org/2000/svg'/>", "Only PNG, JPEG or WebP"),
        (b"%PDF-1.7 not a photo", "Only PNG, JPEG or WebP"),
        (TINY_PNG + b"\x00" * MAX_ATTACHMENT_BYTES, "larger than 5 MB"),
    ],
)
def test_bad_files_are_refused(
    api: TestClient, staff: dict[str, str], draft: dict[str, Any], data: bytes, message: str
) -> None:
    response = _upload(api, draft["id"], staff, data=data)

    assert response.status_code == 400
    assert message in _error(response)["message"]
    assert _error(response)["details"] == {"field": "file"}
    assert api.get(f"{ISSUES}/{draft['id']}", headers=staff).json()["attachments"] == []


def test_an_issue_has_at_most_ten_photos(
    api: TestClient, staff: dict[str, str], draft: dict[str, Any]
) -> None:
    for _ in range(MAX_ATTACHMENTS):
        assert _upload(api, draft["id"], staff).status_code == 201

    response = _upload(api, draft["id"], staff)

    assert response.status_code == 400
    assert "at most 10 photos" in _error(response)["message"]


def test_folders_are_removed_from_the_name(
    api: TestClient, staff: dict[str, str], draft: dict[str, Any]
) -> None:
    photo = _upload(api, draft["id"], staff, name="../../etc/goods.png").json()

    assert photo["file_name"] == "goods.png"


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("C:\\Users\\me\\goods.png", "goods.png"),
        ("go\x07ods\x7f.png", "goods.png"),
        ("  ", "photo"),
        (None, "photo"),
        ("a" * 300, "a" * 255),
    ],
)
def test_safe_file_name(name: str | None, expected: str) -> None:
    assert _safe_file_name(name) == expected


def test_a_long_caption_is_refused(
    api: TestClient, staff: dict[str, str], draft: dict[str, Any]
) -> None:
    assert _upload(api, draft["id"], staff, caption="x" * 201).status_code == 422


# ---- evidence rule ------------------------------------------------------------------
@pytest.mark.parametrize("issue_type", ["DAMAGED_EXPIRED", "INTERNAL_USE", "OTHER"])
def test_an_issue_that_is_not_a_sale_needs_a_photo_to_be_submitted(
    api: TestClient, staff: dict[str, str], coca: int, issue_type: str
) -> None:
    issue = _new_issue(api, staff, coca, issue_type)

    refused = api.post(f"{ISSUES}/{issue['id']}/submit", headers=staff)

    assert refused.status_code == 400
    assert _error(refused)["code"] == "EVIDENCE_REQUIRED"
    assert _error(refused)["details"] == {"field": "attachments"}
    assert api.get(f"{ISSUES}/{issue['id']}", headers=staff).json()["status"] == "DRAFT"

    _upload(api, issue["id"], staff)
    done = api.post(f"{ISSUES}/{issue['id']}/submit", headers=staff)

    assert done.status_code == 200, done.text
    assert done.json()["status"] == "PENDING_APPROVAL"
    assert _stock(api, staff, coca) == 10  # only a manager's approval takes stock out


def test_photos_are_optional_on_a_sale(api: TestClient, staff: dict[str, str], coca: int) -> None:
    sale = _new_issue(api, staff, coca, "SALE")

    assert _upload(api, sale["id"], staff).status_code == 201
    confirmed = api.post(f"{ISSUES}/{sale['id']}/confirm", headers=staff).json()
    assert len(confirmed["attachments"]) == 1


def test_deleting_the_last_photo_blocks_the_submit_again(
    api: TestClient, staff: dict[str, str], draft: dict[str, Any]
) -> None:
    photo = _upload(api, draft["id"], staff).json()
    api.delete(f"{ISSUES}/{draft['id']}/attachments/{photo['id']}", headers=staff)

    response = api.post(f"{ISSUES}/{draft['id']}/submit", headers=staff)

    assert _error(response)["code"] == "EVIDENCE_REQUIRED"


# ---- draft only ---------------------------------------------------------------------
def test_a_draft_photo_can_be_deleted(
    api: TestClient, staff: dict[str, str], draft: dict[str, Any]
) -> None:
    photo = _upload(api, draft["id"], staff).json()

    response = api.delete(f"{ISSUES}/{draft['id']}/attachments/{photo['id']}", headers=staff)

    assert response.status_code == 204
    assert api.get(f"{ISSUES}/{draft['id']}", headers=staff).json()["attachments"] == []
    gone = api.get(f"{ISSUES}/{draft['id']}/attachments/{photo['id']}", headers=staff)
    assert gone.status_code == 404


def test_photos_of_a_submitted_issue_are_locked(
    api: TestClient, staff: dict[str, str], draft: dict[str, Any]
) -> None:
    photo = _upload(api, draft["id"], staff).json()
    api.post(f"{ISSUES}/{draft['id']}/submit", headers=staff)

    added = _upload(api, draft["id"], staff)
    deleted = api.delete(f"{ISSUES}/{draft['id']}/attachments/{photo['id']}", headers=staff)

    assert added.status_code == 409
    assert _error(added)["code"] == "ISSUE_NOT_DRAFT"
    assert deleted.status_code == 409
    kept = api.get(f"{ISSUES}/{draft['id']}/attachments/{photo['id']}", headers=staff)
    assert kept.status_code == 200


def test_photos_of_a_cancelled_issue_are_locked(
    api: TestClient, staff: dict[str, str], draft: dict[str, Any]
) -> None:
    api.post(f"{ISSUES}/{draft['id']}/cancel", headers=staff)

    assert _upload(api, draft["id"], staff).status_code == 409


# ---- who and where ------------------------------------------------------------------
def test_the_manager_can_see_photos_but_not_change_them(
    api: TestClient, staff: dict[str, str], manager: dict[str, str], draft: dict[str, Any]
) -> None:
    photo = _upload(api, draft["id"], staff).json()

    assert _upload(api, draft["id"], manager).status_code == 403
    deleted = api.delete(f"{ISSUES}/{draft['id']}/attachments/{photo['id']}", headers=manager)
    assert deleted.status_code == 403
    seen = api.get(f"{ISSUES}/{draft['id']}/attachments/{photo['id']}", headers=manager)
    assert seen.status_code == 200


def test_the_admin_cannot_see_photos(
    api: TestClient,
    staff: dict[str, str],
    draft: dict[str, Any],
    make_user: Callable,
    login: Callable,
) -> None:
    photo = _upload(api, draft["id"], staff).json()
    make_user("admin", role="ADM")

    response = api.get(f"{ISSUES}/{draft['id']}/attachments/{photo['id']}", headers=login("admin"))

    assert response.status_code == 403


def test_a_photo_is_only_found_under_its_own_issue(
    api: TestClient, staff: dict[str, str], draft: dict[str, Any], coca: int
) -> None:
    photo = _upload(api, draft["id"], staff).json()
    other = _new_issue(api, staff, coca)

    wrong_issue = api.get(f"{ISSUES}/{other['id']}/attachments/{photo['id']}", headers=staff)
    delete_wrong = api.delete(f"{ISSUES}/{other['id']}/attachments/{photo['id']}", headers=staff)

    assert wrong_issue.status_code == 404
    assert delete_wrong.status_code == 404
    assert _upload(api, 9999, staff).status_code == 404


def test_adding_and_deleting_photos_is_in_the_audit_log(
    api: TestClient,
    staff: dict[str, str],
    draft: dict[str, Any],
    make_user: Callable,
    login: Callable,
) -> None:
    photo = _upload(api, draft["id"], staff, name="goods-b.png").json()
    api.delete(f"{ISSUES}/{draft['id']}/attachments/{photo['id']}", headers=staff)
    make_user("admin", role="ADM")

    logs = api.get(
        "/api/v1/audit-logs", headers=login("admin"), params={"entity_type": "STOCK_ISSUE"}
    ).json()["items"]

    assert [(log["changes"], log["reason"]) for log in logs[:2]] == [
        ({"attachment": {"old": "goods-b.png", "new": None}}, "Dented cans"),
        ({"attachment": {"old": None, "new": "goods-b.png"}}, "Dented cans"),
    ]
