import copy
import json
from collections import defaultdict
from collections.abc import Callable
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from warehouse_inventory_backend.core.security import verify_password
from warehouse_inventory_backend.modules.audit_logs.models import AuditLog
from warehouse_inventory_backend.modules.categories.models import Category
from warehouse_inventory_backend.modules.goods_receipts.models import GoodsReceipt
from warehouse_inventory_backend.modules.inventory.models import InventoryBalance, StockMovement
from warehouse_inventory_backend.modules.products.models import Product
from warehouse_inventory_backend.modules.stock_adjustments.models import StockAdjustment
from warehouse_inventory_backend.modules.stock_counts.models import StockCount
from warehouse_inventory_backend.modules.stock_issues.models import (
    StockIssue,
    StockIssueAttachment,
)
from warehouse_inventory_backend.modules.users.models import User
from warehouse_inventory_backend.scripts import load_sample_data as loader_module
from warehouse_inventory_backend.scripts.load_sample_data import (
    PLACEHOLDER_CAPTION,
    SampleDataError,
    load_sample_data,
)

SAMPLE_FILE = Path(__file__).resolve().parents[1] / "seed" / "sample_data.json"
PASSWORD = "Sample123"


@pytest.fixture
def sample() -> dict[str, Any]:
    return json.loads(SAMPLE_FILE.read_text(encoding="utf-8"))


def _row(data: dict[str, Any], ref: str) -> dict[str, Any]:
    return next(row for row in data["stock_issues"] if row["ref"] == ref)


def expected_stock(data: dict[str, Any]) -> dict[str, Decimal]:
    """Stock per SKU computed by hand from the file: confirmed receipts minus confirmed
    sales and approved issues, plus the count variances the adjustment books."""
    stock: dict[str, Decimal] = defaultdict(Decimal)
    for row in data["goods_receipts"]:
        if row["status"] == "CONFIRMED":
            for line in row["lines"]:
                stock[line["sku"]] += Decimal(str(line["quantity"]))
    for row in data["stock_issues"]:
        if row["status"] in ("CONFIRMED", "APPROVED"):
            for line in row["lines"]:
                stock[line["sku"]] -= Decimal(str(line["quantity"]))
    return stock


def test_loads_the_sample_file(session_factory: sessionmaker[Session], sample: dict) -> None:
    with session_factory() as db:
        loader = load_sample_data(db, sample, PASSWORD)

    assert loader.codes["GR-001"] == "GR-000001"
    assert loader.codes["ISS-053"] == "SI-000053"
    assert loader.codes["ADJ-001"] == "SA-000001"

    with session_factory() as db:
        balances = {
            sku: quantity
            for sku, quantity in db.execute(
                select(Product.sku, InventoryBalance.quantity).join(InventoryBalance)
            )
        }
        stock = expected_stock(sample)
        # SC-001 found ELC-004 -2, KIT-004 +1, HOM-003 -1; ADJ-001 books those.
        stock["ELC-004"] -= 2
        stock["KIT-004"] += 1
        stock["HOM-003"] -= 1
        assert balances == {sku: quantity for sku, quantity in stock.items()}

        adjustment = db.scalar(select(StockAdjustment))
        assert {line.product.sku: line.quantity_change for line in adjustment.lines} == {
            "ELC-004": Decimal(-2),
            "KIT-004": Decimal(1),
            "HOM-003": Decimal(-1),
        }
        # The issues that are not sales (ISS-012, ISS-015, ISS-021, ISS-032) have the
        # placeholder photo and were approved by the manager.
        photos = db.scalars(select(StockIssueAttachment).order_by(StockIssueAttachment.id)).all()
        issue_types = db.scalars(
            select(StockIssue.issue_type)
            .join(StockIssueAttachment, StockIssueAttachment.issue_id == StockIssue.id)
            .order_by(StockIssueAttachment.id)
        ).all()
        assert issue_types == ["DAMAGED_EXPIRED", "DAMAGED_EXPIRED", "INTERNAL_USE", "OTHER"]
        approved = db.scalars(select(StockIssue).where(StockIssue.status == "APPROVED")).all()
        assert [issue.code for issue in approved] == [
            loader.codes[ref] for ref in ("ISS-012", "ISS-015", "ISS-021", "ISS-032")
        ]
        assert {issue.approver.username for issue in approved} == {"manager01"}
        assert approved[0].submitted_at.strftime("%Y-%m-%d %H:%M") == "2026-11-14 08:15"
        assert approved[0].approved_at.strftime("%Y-%m-%d %H:%M") == "2026-11-14 08:45"
        assert all(issue.confirmed_by is None for issue in approved)
        assert {photo.caption for photo in photos} == {PLACEHOLDER_CAPTION}
        assert {photo.content_type for photo in photos} == {"image/png"}
        assert all(
            photo.created_at.year == 2026 and photo.created_at.month < 12 for photo in photos
        )
        statuses = dict(db.execute(select(StockCount.id, StockCount.status)).all())
        assert statuses == {1: "COMPLETED", 2: "DRAFT"}
        assert (
            db.scalar(
                select(func.count()).select_from(GoodsReceipt).where(GoodsReceipt.status == "DRAFT")
            )
            == 1
        )

        assert db.scalar(select(Product.status).where(Product.sku == "ELC-008")) == "INACTIVE"
        locked = db.scalar(select(User).where(User.username == "wh_chi"))
        assert locked.status == "LOCKED"
        assert not locked.must_change_password
        assert verify_password(PASSWORD, locked.password_hash)


def test_history_keeps_the_times_of_the_file(
    session_factory: sessionmaker[Session], sample: dict
) -> None:
    with session_factory() as db:
        load_sample_data(db, sample, PASSWORD)

    with session_factory() as db:
        receipt = db.get(GoodsReceipt, 1)  # GR-001
        assert receipt.created_at.strftime("%Y-%m-%d %H:%M") == "2026-11-02 08:34"
        assert receipt.confirmed_at.strftime("%Y-%m-%d %H:%M") == "2026-11-02 08:37"
        first, last = db.execute(
            select(func.min(StockMovement.created_at), func.max(StockMovement.created_at))
        ).one()
        assert first.strftime("%Y-%m-%d") == "2026-11-02"
        assert last.strftime("%Y-%m-%d") == "2026-12-04"
        newest_log = db.scalar(select(func.max(AuditLog.created_at)))
        assert newest_log.strftime("%Y-%m-%d") == "2026-12-04"


def test_refuses_a_database_that_already_has_data(
    session_factory: sessionmaker[Session], sample: dict
) -> None:
    with session_factory() as db:
        db.add(Category(name="Existing"))
        db.commit()

        with pytest.raises(SampleDataError, match="already has data"):
            load_sample_data(db, sample, PASSWORD)
        assert db.scalar(select(func.count()).select_from(User)) == 0  # nothing written


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda d: d["goods_receipts"][0]["lines"][0].update(sku="NOPE"), "unknown SKU 'NOPE'"),
        (lambda d: d["stock_issues"][0].update(created_by="manager01"), "must be a WH user"),
        (lambda d: d["stock_adjustments"][0].update(count_ref="SC-002"), "COMPLETED"),
        (lambda d: d["goods_receipts"][0].update(created_at="2026-11-02 08:34"), "time zone"),
        (lambda d: d.pop("products"), "Missing sections: products"),
        (lambda d: _row(d, "ISS-012").update(approved_by="wh_an"), "must be a MGR user"),
        (lambda d: _row(d, "ISS-012").update(status="CONFIRMED"), "DRAFT, PENDING_APPROVAL"),
        (
            lambda d: _row(d, "ISS-012").update(
                status="REJECTED", rejected_by="manager01", rejected_at="2026-11-14T09:00:00+07:00"
            ),
            "rejection_reason is required",
        ),
    ],
)
def test_rejects_an_invalid_file_before_writing(
    session_factory: sessionmaker[Session],
    sample: dict,
    change: Callable[[dict], Any],
    message: str,
) -> None:
    data = copy.deepcopy(sample)
    change(data)
    with session_factory() as db:
        with pytest.raises(SampleDataError, match=message):
            load_sample_data(db, data, PASSWORD)
        assert db.scalar(select(func.count()).select_from(User)) == 0


def test_keeps_a_user_that_already_exists(
    session_factory: sessionmaker[Session], sample: dict, make_user: Callable[..., User]
) -> None:
    make_user("admin", password="MyOwnPass1", role="ADM")
    with session_factory() as db:
        loader = load_sample_data(db, sample, PASSWORD)
    assert loader.skipped_users == ["admin"]

    with session_factory() as db:
        admin = db.scalar(select(User).where(User.username == "admin"))
        assert verify_password("MyOwnPass1", admin.password_hash)  # password unchanged
        assert db.scalar(select(func.count()).select_from(User)) == 5


@pytest.fixture
def cli(session_factory: sessionmaker[Session], monkeypatch: pytest.MonkeyPatch) -> None:
    """main() on the test database, with the password prompt answered."""
    monkeypatch.setattr(loader_module, "SessionLocal", session_factory)
    monkeypatch.setattr(loader_module.getpass, "getpass", lambda prompt: PASSWORD)


@pytest.mark.usefixtures("cli")
def test_command_line(capsys: pytest.CaptureFixture[str]) -> None:
    assert loader_module.main([str(SAMPLE_FILE)]) == 0
    output = capsys.readouterr().out
    assert "GR-001 -> GR-000001" in output
    assert "Done." in output

    # Second run: the database is no longer empty.
    assert loader_module.main([str(SAMPLE_FILE)]) == 1
    assert "--reset" in capsys.readouterr().err


@pytest.mark.usefixtures("cli")
def test_reset_deletes_everything_then_loads_again(
    session_factory: sessionmaker[Session], monkeypatch: pytest.MonkeyPatch
) -> None:
    assert loader_module.main([str(SAMPLE_FILE)]) == 0
    with session_factory() as db:
        db.add(Category(name="Added by hand"))
        db.commit()

    monkeypatch.setattr("builtins.input", lambda prompt: "RESET")
    assert loader_module.main([str(SAMPLE_FILE), "--reset"]) == 0

    with session_factory() as db:
        assert db.scalar(select(Category.id).where(Category.name == "Added by hand")) is None
        assert db.scalar(select(func.count()).select_from(User)) == 5
        assert db.scalar(select(func.min(GoodsReceipt.id))) == 1  # numbering starts again
        assert db.scalar(select(func.count()).select_from(StockMovement)) == 182


@pytest.mark.usefixtures("cli")
def test_reset_needs_the_word_reset(
    session_factory: sessionmaker[Session], monkeypatch: pytest.MonkeyPatch
) -> None:
    assert loader_module.main([str(SAMPLE_FILE)]) == 0
    monkeypatch.setattr("builtins.input", lambda prompt: "yes")
    assert loader_module.main([str(SAMPLE_FILE), "--reset"]) == 1
    with session_factory() as db:
        assert db.scalar(select(func.count()).select_from(GoodsReceipt)) == 16  # untouched


@pytest.mark.usefixtures("cli")
def test_reset_never_runs_with_an_invalid_file(
    session_factory: sessionmaker[Session],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    sample: dict,
) -> None:
    assert loader_module.main([str(SAMPLE_FILE)]) == 0
    sample["products"][0]["category"] = "Unknown"
    bad_file = tmp_path / "bad.json"
    bad_file.write_text(json.dumps(sample), encoding="utf-8")
    monkeypatch.setattr("builtins.input", lambda prompt: "RESET")

    assert loader_module.main([str(bad_file), "--reset"]) == 1
    with session_factory() as db:
        assert db.scalar(select(func.count()).select_from(GoodsReceipt)) == 16  # untouched


def test_command_line_rejects_mismatched_passwords(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = iter([PASSWORD, "Different1"])
    monkeypatch.setattr(loader_module.getpass, "getpass", lambda prompt: next(answers))
    assert loader_module.main([str(SAMPLE_FILE)]) == 1
    assert "do not match" in capsys.readouterr().err
