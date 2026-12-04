from collections.abc import Callable
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from warehouse_inventory_backend.modules.inventory import service
from warehouse_inventory_backend.modules.inventory.models import (
    InventoryBalance,
    MovementType,
    StockMovement,
)
from warehouse_inventory_backend.modules.inventory.service import InsufficientStockError
from warehouse_inventory_backend.modules.users.models import User
from warehouse_inventory_backend.modules.warehouses.service import get_default_warehouse

INVENTORY = "/api/v1/inventory"
MOVEMENTS = "/api/v1/inventory/movements"


@pytest.fixture
def staff_user(make_user: Callable) -> User:
    return make_user("wh", role="WH")


@pytest.fixture
def staff(staff_user: User, login: Callable) -> dict[str, str]:
    return login("wh")


@pytest.fixture
def manager(make_user: Callable, login: Callable) -> dict[str, str]:
    make_user("mgr", role="MGR")
    return login("mgr")


@pytest.fixture
def make_product(api: TestClient, manager: dict[str, str]) -> Callable[..., int]:
    category_id = api.post(
        "/api/v1/categories", headers=manager, json={"name": "Beverages"}
    ).json()["id"]

    def _make_product(sku: str, minimum_stock: int = 0) -> int:
        payload = {
            "sku": sku,
            "name": f"Product {sku}",
            "category_id": category_id,
            "base_unit": "can",
            "minimum_stock": minimum_stock,
        }
        return api.post("/api/v1/products", headers=manager, json=payload).json()["id"]

    return _make_product


@pytest.fixture
def change_stock(
    session_factory: sessionmaker[Session], staff_user: User
) -> Callable[..., StockMovement]:
    """Apply one stock change and commit, like a confirmed one-line document would."""

    def _change(
        product_id: int, quantity: str, movement_type: MovementType = MovementType.RECEIPT
    ) -> StockMovement:
        with session_factory() as db:
            movement = service.apply_stock_change(
                db,
                product_id=product_id,
                warehouse_id=get_default_warehouse(db).id,
                quantity_change=Decimal(quantity),
                movement_type=movement_type,
                created_by=staff_user.id,
            )
            db.commit()
            return movement

    return _change


def _quantity(session_factory: sessionmaker[Session], product_id: int) -> Decimal:
    with session_factory() as db:
        balance = db.scalar(
            select(InventoryBalance).where(InventoryBalance.product_id == product_id)
        )
        return balance.quantity if balance else Decimal(0)


# --- apply_stock_change: the stock rules -------------------------------------------


def test_receipt_and_issue_change_stock_and_record_movements(
    session_factory: sessionmaker[Session],
    make_product: Callable,
    change_stock: Callable,
) -> None:
    product_id = make_product("COCA")

    received = change_stock(product_id, "10")
    issued = change_stock(product_id, "-3.5", MovementType.ISSUE)

    assert received.balance_after == Decimal(10)
    assert issued.balance_after == Decimal("6.5")
    assert _quantity(session_factory, product_id) == Decimal("6.5")


def test_cannot_issue_more_than_available(
    session_factory: sessionmaker[Session],
    make_product: Callable,
    change_stock: Callable,
) -> None:
    product_id = make_product("COCA")
    change_stock(product_id, "5")

    with pytest.raises(InsufficientStockError) as error:
        change_stock(product_id, "-8", MovementType.ISSUE)

    assert error.value.details == {"product_id": product_id, "available": 5, "requested": 8}
    assert _quantity(session_factory, product_id) == Decimal(5)  # unchanged


def test_cannot_issue_a_product_that_was_never_received(
    make_product: Callable, change_stock: Callable
) -> None:
    product_id = make_product("COCA")

    with pytest.raises(InsufficientStockError):
        change_stock(product_id, "-1", MovementType.ISSUE)


@pytest.mark.parametrize(
    ("quantity", "movement_type"),
    [("0", MovementType.ADJUSTMENT), ("-1", MovementType.RECEIPT), ("1", MovementType.ISSUE)],
)
def test_rejects_zero_or_wrong_sign(
    make_product: Callable, change_stock: Callable, quantity: str, movement_type: MovementType
) -> None:
    product_id = make_product("COCA")

    with pytest.raises(ValueError):
        change_stock(product_id, quantity, movement_type)


def test_failed_line_rolls_back_the_whole_document(
    session_factory: sessionmaker[Session],
    staff_user: User,
    make_product: Callable,
    change_stock: Callable,
) -> None:
    """NFR-020: line 1 is fine, line 2 has too little stock -> nothing is saved."""
    coca, pepsi = make_product("COCA"), make_product("PEPSI")
    change_stock(coca, "5")

    with session_factory() as db:
        warehouse_id = get_default_warehouse(db).id
        line = {"warehouse_id": warehouse_id, "created_by": staff_user.id}
        service.apply_stock_change(
            db, product_id=coca, quantity_change=Decimal(-2), movement_type="ISSUE", **line
        )
        with pytest.raises(InsufficientStockError):
            service.apply_stock_change(
                db, product_id=pepsi, quantity_change=Decimal(-1), movement_type="ISSUE", **line
            )
        db.rollback()

    assert _quantity(session_factory, coca) == Decimal(5)


def test_same_product_twice_in_one_document(
    session_factory: sessionmaker[Session], staff_user: User, make_product: Callable
) -> None:
    product_id = make_product("COCA")

    with session_factory() as db:
        line = {
            "product_id": product_id,
            "warehouse_id": get_default_warehouse(db).id,
            "movement_type": MovementType.RECEIPT,
            "created_by": staff_user.id,
        }
        service.apply_stock_change(db, quantity_change=Decimal(4), **line)
        second = service.apply_stock_change(db, quantity_change=Decimal(6), **line)
        db.commit()

    assert second.balance_after == Decimal(10)
    assert _quantity(session_factory, product_id) == Decimal(10)


def test_balance_matches_sum_of_movements(
    session_factory: sessionmaker[Session], make_product: Callable, change_stock: Callable
) -> None:
    """NFR-021: the balance always reconciles with the movement history."""
    product_id = make_product("COCA")
    change_stock(product_id, "20")
    change_stock(product_id, "-7", MovementType.ISSUE)
    change_stock(product_id, "-1.25", MovementType.ADJUSTMENT)

    with session_factory() as db:
        total = db.scalar(
            select(func.sum(StockMovement.quantity_change)).where(
                StockMovement.product_id == product_id
            )
        )

    assert total == _quantity(session_factory, product_id) == Decimal("11.75")


# --- GET /inventory -------------------------------------------------------------------


def test_inventory_lists_every_product_with_stock_status(
    api: TestClient, staff: dict[str, str], make_product: Callable, change_stock: Callable
) -> None:
    out_of_stock = make_product("A-NONE", minimum_stock=5)  # never received
    low = make_product("B-LOW", minimum_stock=10)
    ok = make_product("C-OK", minimum_stock=10)
    change_stock(low, "3")
    change_stock(ok, "10")  # equal to the minimum is not low (FR-054: "below")

    body = api.get(INVENTORY, headers=staff, params={"sort_by": "sku"}).json()

    assert body["total"] == 3
    assert [(i["product_id"], i["quantity"], i["stock_status"]) for i in body["items"]] == [
        (out_of_stock, 0, "OUT_OF_STOCK"),
        (low, 3, "LOW_STOCK"),
        (ok, 10, "IN_STOCK"),
    ]


def test_inventory_filters_and_sorts(
    api: TestClient, staff: dict[str, str], make_product: Callable, change_stock: Callable
) -> None:
    low = make_product("COCA", minimum_stock=10)
    full = make_product("PEPSI", minimum_stock=1)
    change_stock(low, "2")
    change_stock(full, "50")

    low_only = api.get(INVENTORY, headers=staff, params={"stock_status": "LOW_STOCK"}).json()
    searched = api.get(INVENTORY, headers=staff, params={"search": "pep"}).json()
    by_quantity = api.get(
        INVENTORY, headers=staff, params={"sort_by": "quantity", "sort_order": "desc"}
    ).json()

    assert [i["sku"] for i in low_only["items"]] == ["COCA"]
    assert [i["sku"] for i in searched["items"]] == ["PEPSI"]
    assert [i["sku"] for i in by_quantity["items"]] == ["PEPSI", "COCA"]


def test_get_one_inventory_item(
    api: TestClient, staff: dict[str, str], make_product: Callable, change_stock: Callable
) -> None:
    product_id = make_product("COCA")
    change_stock(product_id, "12.5")

    item = api.get(f"{INVENTORY}/{product_id}", headers=staff)

    assert item.status_code == 200
    assert item.json()["quantity"] == 12.5
    assert api.get(f"{INVENTORY}/999", headers=staff).status_code == 404


def test_inventory_needs_inventory_view_permission(
    api: TestClient, manager: dict[str, str], make_user: Callable, login: Callable
) -> None:
    make_user("admin", role="ADM")

    assert api.get(INVENTORY, headers=manager).status_code == 200
    assert api.get(INVENTORY, headers=login("admin")).status_code == 403
    assert api.get(INVENTORY).status_code == 401


def test_stock_cannot_be_changed_through_the_api(
    api: TestClient, manager: dict[str, str], make_product: Callable
) -> None:
    """BR-01: no endpoint writes stock directly."""
    product_id = make_product("COCA")

    assert api.post(INVENTORY, headers=manager, json={}).status_code == 405
    assert api.patch(f"{INVENTORY}/{product_id}", headers=manager, json={}).status_code == 405
    assert api.delete(f"{INVENTORY}/{product_id}", headers=manager).status_code == 405
    assert api.post(MOVEMENTS, headers=manager, json={}).status_code == 405


# --- GET /inventory/movements -----------------------------------------------------------


def test_movements_newest_first_with_filters(
    api: TestClient, staff: dict[str, str], make_product: Callable, change_stock: Callable
) -> None:
    coca, pepsi = make_product("COCA"), make_product("PEPSI")
    change_stock(coca, "10")
    change_stock(pepsi, "4")
    change_stock(coca, "-3", MovementType.ISSUE)

    everything = api.get(MOVEMENTS, headers=staff).json()
    coca_only = api.get(MOVEMENTS, headers=staff, params={"product_id": coca}).json()
    issues = api.get(MOVEMENTS, headers=staff, params={"movement_type": "ISSUE"}).json()

    assert [(m["sku"], m["quantity_change"]) for m in everything["items"]] == [
        ("COCA", -3),
        ("PEPSI", 4),
        ("COCA", 10),
    ]
    first = everything["items"][0]
    assert first["balance_after"] == 7
    assert first["created_by_name"] == "Wh"
    assert coca_only["total"] == 2
    assert issues["total"] == 1


def test_movements_filter_by_time(
    api: TestClient, staff: dict[str, str], make_product: Callable, change_stock: Callable
) -> None:
    change_stock(make_product("COCA"), "10")

    since_2000 = api.get(
        MOVEMENTS, headers=staff, params={"date_from": "2000-01-01T00:00:00+07:00"}
    ).json()
    before_2000 = api.get(
        MOVEMENTS, headers=staff, params={"date_to": "2000-01-01T00:00:00+07:00"}
    ).json()
    no_timezone = api.get(MOVEMENTS, headers=staff, params={"date_from": "2000-01-01T00:00:00"})

    assert since_2000["total"] == 1
    assert before_2000["total"] == 0
    assert no_timezone.status_code == 422  # a time zone is required
