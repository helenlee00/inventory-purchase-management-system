"""The API must return every error as {"error": {"code", "message", "details"}}."""

from typing import Annotated

import pytest
from fastapi import FastAPI, Query
from fastapi.testclient import TestClient
from pydantic import BaseModel, Field

from warehouse_inventory_backend.common.error_handlers import register_exception_handlers
from warehouse_inventory_backend.common.exceptions import ConflictError, NotFoundError
from warehouse_inventory_backend.common.schemas import Page, Pagination
from warehouse_inventory_backend.core.config import get_settings
from warehouse_inventory_backend.main import create_app


class LineIn(BaseModel):
    product_id: int
    quantity: int = Field(gt=0)


class ReceiptIn(BaseModel):
    supplier_id: int
    items: list[LineIn] = Field(min_length=1)


@pytest.fixture
def error_client() -> TestClient:
    app = FastAPI()
    register_exception_handlers(app)

    @app.get("/items/{item_id}")
    def get_item(item_id: int) -> dict[str, int]:
        raise NotFoundError("Item not found", details={"item_id": item_id})

    @app.post("/items")
    def create_item() -> None:
        raise ConflictError("SKU already exists")

    @app.get("/search")
    def search(q: Annotated[str, Query(min_length=2)]) -> dict[str, str]:
        return {"q": q}

    @app.get("/boom")
    def boom() -> None:
        raise RuntimeError("unexpected")

    @app.post("/receipts")
    def create_receipt(data: ReceiptIn) -> ReceiptIn:
        return data

    @app.get("/paged")
    def paged(pagination: Pagination, total: int = 0) -> Page[int]:
        return Page[int].create(items=[], total=total, params=pagination)

    return TestClient(app, raise_server_exceptions=False)


def test_app_error_uses_standard_shape(error_client: TestClient) -> None:
    response = error_client.get("/items/7")

    assert response.status_code == 404
    assert response.json() == {
        "error": {"code": "NOT_FOUND", "message": "Item not found", "details": {"item_id": 7}}
    }


def test_conflict_error(error_client: TestClient) -> None:
    response = error_client.post("/items")

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "CONFLICT"


def test_unknown_route_uses_standard_shape(error_client: TestClient) -> None:
    response = error_client.get("/does-not-exist")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


def test_wrong_method_uses_standard_shape(error_client: TestClient) -> None:
    response = error_client.delete("/items")

    assert response.status_code == 405
    assert response.json()["error"]["code"] == "METHOD_NOT_ALLOWED"


def test_validation_error_lists_fields(error_client: TestClient) -> None:
    response = error_client.get("/search", params={"q": "a"})

    assert response.status_code == 422
    body = response.json()["error"]
    assert body["code"] == "VALIDATION_ERROR"
    assert body["details"][0]["field"] == "q"
    assert body["details"][0]["location"] == "query"


def test_validation_error_points_to_nested_form_field(error_client: TestClient) -> None:
    response = error_client.post(
        "/receipts", json={"supplier_id": 2, "items": [{"product_id": 1, "quantity": 0}]}
    )

    assert response.status_code == 422
    detail = response.json()["error"]["details"][0]
    assert detail["field"] == "items.0.quantity"
    assert detail["location"] == "body"
    assert detail["type"] == "greater_than"


def test_unhandled_error_hides_internals(error_client: TestClient) -> None:
    response = error_client.get("/boom")

    assert response.status_code == 500
    assert response.json() == {
        "error": {
            "code": "INTERNAL_SERVER_ERROR",
            "message": "An unexpected error occurred",
            "details": None,
        }
    }


def test_real_app_returns_json_for_unhandled_errors() -> None:
    # Guards against FastAPI(debug=True), which swaps our handler for a text traceback.
    app = create_app()

    @app.get("/api/v1/_boom")
    def boom() -> None:
        raise RuntimeError("secret internals")

    response = TestClient(app, raise_server_exceptions=False).get("/api/v1/_boom")

    assert response.status_code == 500
    assert response.headers["content-type"] == "application/json"
    assert response.json()["error"]["code"] == "INTERNAL_SERVER_ERROR"
    assert "secret internals" not in response.text


def test_pagination_defaults_and_limits(error_client: TestClient) -> None:
    assert error_client.get("/paged").json() == {
        "items": [],
        "total": 0,
        "page": 1,
        "limit": 20,
        "total_pages": 0,
    }
    assert error_client.get("/paged", params={"limit": 101}).status_code == 422
    assert error_client.get("/paged", params={"page": 0}).status_code == 422


def test_pagination_computes_total_pages(error_client: TestClient) -> None:
    body = error_client.get("/paged", params={"total": 45, "limit": 20, "page": 3}).json()

    assert body["total_pages"] == 3
    assert body["page"] == 3
    assert body["limit"] == 20


def test_unexpected_error_keeps_cors_headers() -> None:
    """A 500 must still carry CORS headers, or the browser shows only "Network Error"."""
    app = create_app()

    @app.get("/boom")
    def boom() -> None:
        raise RuntimeError("database table missing")

    origin = get_settings().cors_origins[0]
    client = TestClient(app, raise_server_exceptions=False)

    response = client.get("/boom", headers={"Origin": origin})

    assert response.status_code == 500
    assert response.headers["access-control-allow-origin"] == origin
    assert response.headers["x-request-id"]
    assert response.json()["error"]["code"] == "INTERNAL_SERVER_ERROR"
