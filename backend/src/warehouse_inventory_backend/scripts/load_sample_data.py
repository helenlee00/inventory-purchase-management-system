"""Load the sample data (backend/seed/sample_data.json) into an empty database.

Every document is replayed through the real services, in time order: receipts and
sales are created and confirmed, other issues are created, submitted and approved or
rejected by a manager, counts are counted and submitted, adjustments are made from
counts. An issue that is not a sale gets a placeholder evidence photo before it is
submitted (the file has no real photos). Stock balances, movements and audit logs
therefore come from the same code as in production. After each step, the timestamps
that step wrote are moved back to the time given in the file, so the history reads as
it happened.

Usage (from backend/, after `uv run alembic upgrade head`):
    uv run python -m warehouse_inventory_backend.scripts.load_sample_data [path] [--reset]

Every sample user gets the password typed at the prompt (test data only). The database
must not hold categories, suppliers, products or documents yet. --reset first deletes
ALL users and data (roles, permissions and the warehouse stay), after asking you to
type RESET. Never use it on a database with real data.
"""

import argparse
import getpass
import json
import struct
import sys
import zlib
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

from sqlalchemy import DateTime, Table, case, func, or_, select, text, update
from sqlalchemy.orm import Session

from warehouse_inventory_backend.common.exceptions import AppError
from warehouse_inventory_backend.common.models import RecordStatus
from warehouse_inventory_backend.core.database import Base, SessionLocal
from warehouse_inventory_backend.core.security import MIN_PASSWORD_LENGTH
from warehouse_inventory_backend.modules.categories import service as categories
from warehouse_inventory_backend.modules.categories.models import Category
from warehouse_inventory_backend.modules.categories.schemas import CategoryCreate
from warehouse_inventory_backend.modules.goods_receipts import service as receipts
from warehouse_inventory_backend.modules.goods_receipts.models import GoodsReceipt
from warehouse_inventory_backend.modules.goods_receipts.schemas import GoodsReceiptCreate
from warehouse_inventory_backend.modules.inventory.models import InventoryBalance, StockMovement
from warehouse_inventory_backend.modules.products import service as products
from warehouse_inventory_backend.modules.products.models import Product
from warehouse_inventory_backend.modules.products.schemas import ProductCreate
from warehouse_inventory_backend.modules.stock_adjustments import service as adjustments
from warehouse_inventory_backend.modules.stock_adjustments.schemas import StockAdjustmentCreate
from warehouse_inventory_backend.modules.stock_counts import service as counts
from warehouse_inventory_backend.modules.stock_counts.models import StockCount
from warehouse_inventory_backend.modules.stock_counts.schemas import (
    StockCountCreate,
    StockCountUpdate,
)
from warehouse_inventory_backend.modules.stock_issues import service as issues
from warehouse_inventory_backend.modules.stock_issues.models import StockIssue
from warehouse_inventory_backend.modules.stock_issues.schemas import StockIssueCreate
from warehouse_inventory_backend.modules.suppliers import service as suppliers
from warehouse_inventory_backend.modules.suppliers.models import Supplier
from warehouse_inventory_backend.modules.suppliers.schemas import SupplierCreate
from warehouse_inventory_backend.modules.users import service as users
from warehouse_inventory_backend.modules.users.models import User
from warehouse_inventory_backend.modules.users.schemas import UserCreate, UserUpdate

DEFAULT_PATH = Path(__file__).resolve().parents[3] / "seed" / "sample_data.json"

# Users, categories, suppliers and products exist before the first document.
MASTER_DATA_TIME = datetime.fromisoformat("2026-11-01T08:00:00+07:00")

SECTIONS = (
    "users",
    "categories",
    "suppliers",
    "products",
    "goods_receipts",
    "stock_issues",
    "stock_counts",
    "stock_adjustments",
)
DOCUMENT_SECTIONS = ("goods_receipts", "stock_issues", "stock_counts", "stock_adjustments")
# Statuses of an issue that is not a sale, once it was submitted to a manager.
ISSUE_APPROVAL_STATUSES = ("PENDING_APPROVAL", "APPROVED", "REJECTED")
DOCUMENT_TIME_FIELDS = ("created_at", "confirmed_at", "submitted_at", "approved_at", "rejected_at")

Step = tuple[datetime, str | None, Callable[[], Any]]  # (when, who, service call)

PLACEHOLDER_CAPTION = "Sample data: placeholder, not a real photo"


class SampleDataError(Exception):
    """The file is invalid or the database is not empty. Nothing was written."""


def _number(value: Any) -> Decimal | None:
    return None if value is None else Decimal(str(value))


# ---- checks before writing ---------------------------------------------------------
def validate(data: dict[str, Any]) -> None:
    """Check references and required values before anything is written, so a bad file
    cannot leave a half-loaded database. The services validate the rest on create."""
    missing = [section for section in SECTIONS if not isinstance(data.get(section), list)]
    if missing:
        raise SampleDataError(f"Missing sections: {', '.join(missing)}")

    errors: list[str] = []
    roles = {row["username"]: row["role"] for row in data["users"]}
    category_names = {row["name"] for row in data["categories"]}
    supplier_names = {row["name"] for row in data["suppliers"]}
    skus = {row["sku"] for row in data["products"]}
    if "ADM" not in roles.values() or "MGR" not in roles.values():
        errors.append("users: at least one ADM and one MGR user are required")
    for section, key in (
        ("users", "username"),
        ("categories", "name"),
        ("suppliers", "name"),
        ("products", "sku"),
    ):
        if len(data[section]) != len({row[key] for row in data[section]}):
            errors.append(f"{section}: the same {key} is listed twice")
    for row in data["products"]:
        if row["category"] not in category_names:
            errors.append(f"{row['sku']}: unknown category '{row['category']}'")

    def check_time(ref: str, field: str, value: Any) -> None:
        try:
            if datetime.fromisoformat(value).tzinfo is None:
                errors.append(f"{ref}.{field}: '{value}' has no time zone (e.g. +07:00)")
        except (TypeError, ValueError):
            errors.append(f"{ref}.{field}: '{value}' is not an ISO date-time")

    def check_user(ref: str, field: str, username: Any, role: str) -> None:
        if roles.get(username) != role:
            errors.append(f"{ref}: {field} '{username}' must be a {role} user from users")

    def check_document(row: dict[str, Any], statuses: tuple[str, ...]) -> None:
        ref = row.get("ref", "?")
        if row.get("status") not in statuses:
            errors.append(f"{ref}: status must be one of {', '.join(statuses)}")
        check_time(ref, "created_at", row.get("created_at"))
        check_user(ref, "created_by", row.get("created_by"), "WH")
        if row.get("status") == "CONFIRMED":
            check_time(ref, "confirmed_at", row.get("confirmed_at"))
            check_user(ref, "confirmed_by", row.get("confirmed_by"), "WH")
        line_skus = [line.get("sku") for line in row.get("lines") or []]
        if not line_skus:
            errors.append(f"{ref}: no lines")
        if len(line_skus) != len(set(line_skus)):
            errors.append(f"{ref}: the same SKU is on two lines")
        errors.extend(f"{ref}: unknown SKU '{sku}'" for sku in line_skus if sku not in skus)

    for row in data["goods_receipts"]:
        check_document(row, ("DRAFT", "CONFIRMED"))
        if row.get("supplier") not in supplier_names:
            errors.append(f"{row.get('ref')}: unknown supplier '{row.get('supplier')}'")
    for row in data["stock_issues"]:
        if row.get("issue_type") == "SALE":
            check_document(row, ("DRAFT", "CONFIRMED"))
            continue
        check_document(row, ("DRAFT", *ISSUE_APPROVAL_STATUSES))
        ref, status = row.get("ref", "?"), row.get("status")
        if status in ISSUE_APPROVAL_STATUSES:
            check_time(ref, "submitted_at", row.get("submitted_at"))
        if status in ("APPROVED", "REJECTED"):
            done = "approved" if status == "APPROVED" else "rejected"
            check_time(ref, f"{done}_at", row.get(f"{done}_at"))
            check_user(ref, f"{done}_by", row.get(f"{done}_by"), "MGR")
        if status == "REJECTED" and not (row.get("rejection_reason") or "").strip():
            errors.append(f"{ref}: rejection_reason is required for a REJECTED issue")
    for row in data["stock_counts"]:
        check_document(row, ("DRAFT", "COMPLETED"))
    completed = {row["ref"] for row in data["stock_counts"] if row.get("status") == "COMPLETED"}
    for row in data["stock_adjustments"]:
        ref = row.get("ref", "?")
        check_time(ref, "created_at", row.get("created_at"))
        check_user(ref, "created_by", row.get("created_by"), "MGR")
        if row.get("count_ref") not in completed:
            errors.append(f"{ref}: count_ref must name a COMPLETED stock count")

    if errors:
        raise SampleDataError("Invalid sample data:\n  - " + "\n  - ".join(errors))


def check_empty(db: Session) -> None:
    for model in (Category, Supplier, Product, GoodsReceipt, StockIssue, StockCount):
        if db.scalar(select(func.count()).select_from(model)):
            raise SampleDataError(
                f"The database already has data (table {model.__tablename__}). Run again "
                "with --reset to delete ALL users and data first."
            )


# Created by migrations, needed by everything else: never deleted by --reset.
KEPT_TABLES = {"roles", "permissions", "role_permissions", "warehouses"}


def reset_database(db: Session) -> None:
    """Delete every user and all business data. Roles, permissions and the warehouse
    stay; numbering starts again at 1 (GR-000001, ...)."""
    tables = [t for t in reversed(Base.metadata.sorted_tables) if t.name not in KEPT_TABLES]
    if db.get_bind().dialect.name == "postgresql":
        # All tables in one TRUNCATE, so foreign keys between them are not a problem.
        names = ", ".join(f'"{table.name}"' for table in tables)
        db.execute(text(f"TRUNCATE {names} RESTART IDENTITY"))
    else:  # SQLite (tests): children first; ids restart by themselves on empty tables
        for table in tables:
            db.execute(table.delete())
    db.commit()


def verify(db: Session) -> None:
    """Each stock balance must equal the sum of its movements (NFR-021)."""
    totals = dict(
        db.execute(
            select(StockMovement.product_id, func.sum(StockMovement.quantity_change)).group_by(
                StockMovement.product_id
            )
        ).all()
    )
    for balance in db.scalars(select(InventoryBalance)):
        if totals.get(balance.product_id, Decimal(0)) != balance.quantity:
            raise SampleDataError(f"Stock of product {balance.product_id} does not match movements")


def placeholder_png(width: int = 320, height: int = 200) -> bytes:
    """A plain grey PNG with a darker cross, built by hand (no image library needed)."""

    def chunk(kind: bytes, body: bytes) -> bytes:
        crc = zlib.crc32(kind + body) & 0xFFFFFFFF
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", crc)

    rows = bytearray()
    for y in range(height):
        rows.append(0)  # filter: none
        for x in range(width):
            on_cross = (
                abs(x * height - y * width) < width * 2
                or abs((width - x) * height - y * width) < width * 2
            )
            rows.append(150 if on_cross else 220)
    header = struct.pack(">IIBBBBB", width, height, 8, 0, 0, 0, 0)  # 8-bit grey
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(bytes(rows), 9))
        + chunk(b"IEND", b"")
    )


# ---- loading -------------------------------------------------------------------------
class SampleDataLoader:
    def __init__(self, db: Session, data: dict[str, Any], password: str) -> None:
        self.db = db
        self.data = data
        self.password = password
        self.roles = {row["username"]: row["role"] for row in data["users"]}
        self.admin = next(name for name, role in self.roles.items() if role == "ADM")
        self.manager = next(name for name, role in self.roles.items() if role == "MGR")

        # Anything written from now on is ours and gets moved back in time.
        self.since = datetime.now(UTC) - timedelta(minutes=1)
        self.time_columns: dict[Table, list[Any]] = {
            table: columns
            for table in Base.metadata.sorted_tables
            if (columns := [c for c in table.columns if isinstance(c.type, DateTime)])
        }

        self.user_ids: dict[str, int] = {}
        self.skipped_users: list[str] = []  # usernames that were already in the database
        self.category_ids: dict[str, int] = {}
        self.supplier_ids: dict[str, int] = {}
        self.product_ids: dict[str, int] = {}
        self.document_ids: dict[str, int] = {}  # file ref -> id
        self.codes: dict[str, str] = {}  # file ref -> number in the system, e.g. GR-000001

    def run(self) -> None:
        latest = max([MASTER_DATA_TIME, *self._document_times()])
        if latest >= self.since:
            raise SampleDataError(f"Times in the file must be in the past (latest: {latest})")

        self._load_master_data()
        steps = self._document_steps()
        for moment, actor, action in steps:
            self._step(moment, actor, action)
        # Statuses last: older documents could still use what is inactive now, and
        # locked users had already done their work.
        end = (steps[-1][0] if steps else MASTER_DATA_TIME) + timedelta(minutes=1)
        for moment, actor, action in self._status_steps(end):
            self._step(moment, actor, action)

    def _step(self, moment: datetime, actor: str | None, action: Callable[[], Any]) -> Any:
        """Run one service call as `actor`, then date everything it wrote at `moment`."""
        self.db.info["actor_id"] = self.user_ids.get(actor) if actor else None
        result = action()
        for table, columns in self.time_columns.items():
            self.db.execute(
                update(table)
                .where(or_(*(column >= self.since for column in columns)))
                # One UPDATE per table with every time column: setting updated_at
                # explicitly stops its onupdate from writing "now" again.
                .values(
                    {
                        column.name: case((column >= self.since, moment), else_=column)
                        for column in columns
                    }
                )
            )
        self.db.commit()
        self.db.expire_all()
        return result

    def _document_times(self) -> list[datetime]:
        return [
            datetime.fromisoformat(row[field])
            for section in DOCUMENT_SECTIONS
            for row in self.data[section]
            for field in DOCUMENT_TIME_FIELDS
            if row.get(field)
        ]

    # ---- master data
    def _load_master_data(self) -> None:
        moment = MASTER_DATA_TIME
        for row in sorted(self.data["users"], key=lambda row: row["role"] != "ADM"):
            self._load_user(row)
        for row in self.data["categories"]:
            data = CategoryCreate(name=row["name"], description=row.get("description"))
            category = self._step(
                moment, self.manager, lambda d=data: categories.create_category(self.db, d)
            )
            self.category_ids[row["name"]] = category.id
        for row in self.data["suppliers"]:
            data = SupplierCreate(
                name=row["name"],
                contact_person=row.get("contact_person"),
                phone=row.get("phone"),
                email=row.get("email"),
                address=row.get("address"),
            )
            supplier = self._step(
                moment, self.manager, lambda d=data: suppliers.create_supplier(self.db, d)
            )
            self.supplier_ids[row["name"]] = supplier.id
        for row in self.data["products"]:
            data = ProductCreate(
                sku=row["sku"],
                name=row["name"],
                category_id=self.category_ids[row["category"]],
                base_unit=row["base_unit"],
                minimum_stock=_number(row.get("minimum_stock", 0)),
            )
            product = self._step(
                moment, self.manager, lambda d=data: products.create_product(self.db, d)
            )
            self.product_ids[row["sku"]] = product.id

    def _load_user(self, row: dict[str, Any]) -> None:
        existing = self.db.scalar(select(User.id).where(User.username == row["username"]))
        if existing is not None:  # e.g. the admin created with create_admin: keep it
            self.user_ids[row["username"]] = existing
            self.skipped_users.append(row["username"])
            return
        data = UserCreate(
            username=row["username"],
            full_name=row["full_name"],
            email=row.get("email"),
            role=row["role"],
            temporary_password=self.password,
        )

        def create() -> User:
            user = users.create_user(self.db, data)
            user.must_change_password = False  # test accounts: log in straight away
            return user

        # The first admin is created by nobody; everyone else by that admin.
        actor = self.admin if self.admin in self.user_ids else None
        self.user_ids[row["username"]] = self._step(MASTER_DATA_TIME, actor, create).id

    # ---- documents
    def _document_steps(self) -> list[Step]:
        """Every document step, sorted by time (file order for equal times)."""
        steps: list[Step] = []
        for row in self.data["goods_receipts"]:
            steps += self._document(
                row, receipts.create_receipt, receipts.confirm_receipt, self._receipt_data(row)
            )
        for row in self.data["stock_issues"]:
            if row["issue_type"] == "SALE":
                steps += self._document(
                    row, issues.create_issue, issues.confirm_issue, self._issue_data(row)
                )
            else:
                steps += self._issue_for_approval(row)
        for row in self.data["stock_counts"]:
            steps += self._count(row)
        for row in self.data["stock_adjustments"]:
            steps.append(
                (
                    datetime.fromisoformat(row["created_at"]),
                    row["created_by"],
                    lambda r=row: self._adjust(r),
                )
            )
        # sorted() is stable: create stays before confirm when both have the same time.
        return sorted(steps, key=lambda step: step[0])

    def _document(
        self, row: dict[str, Any], create: Callable, confirm: Callable, data: Any
    ) -> list[Step]:
        steps: list[Step] = [
            (
                datetime.fromisoformat(row["created_at"]),
                row["created_by"],
                lambda: self._create(row, create, data),
            ),
        ]
        if row["status"] == "CONFIRMED":
            steps.append(
                (
                    datetime.fromisoformat(row["confirmed_at"]),
                    row["confirmed_by"],
                    lambda: confirm(
                        self.db, self.document_ids[row["ref"]], self.user_ids[row["confirmed_by"]]
                    ),
                )
            )
        return steps

    def _count(self, row: dict[str, Any]) -> list[Step]:
        """Start the count, enter the counted quantities, then submit it if COMPLETED."""
        moment, user = datetime.fromisoformat(row["created_at"]), row["created_by"]
        start = StockCountCreate(
            count_date=row["count_date"],
            note=row.get("note"),
            product_ids=[self.product_ids[line["sku"]] for line in row["lines"]],
        )
        counted = StockCountUpdate(
            lines=[
                {
                    "product_id": self.product_ids[line["sku"]],
                    "counted_quantity": _number(line.get("counted_quantity")),
                }
                for line in row["lines"]
            ]
        )
        steps: list[Step] = [
            (moment, user, lambda: self._create(row, counts.create_count, start)),
            (
                moment,
                user,
                lambda: counts.update_count(self.db, self.document_ids[row["ref"]], counted),
            ),
        ]
        if row["status"] == "COMPLETED":
            steps.append(
                (
                    moment,
                    user,
                    lambda: counts.complete_count(
                        self.db, self.document_ids[row["ref"]], self.user_ids[user]
                    ),
                )
            )
        return steps

    def _issue_for_approval(self, row: dict[str, Any]) -> list[Step]:
        """Not a sale: create it, add a photo and submit it, then a manager approves or
        rejects it."""
        user = row["created_by"]
        steps: list[Step] = [
            (
                datetime.fromisoformat(row["created_at"]),
                user,
                lambda: self._create(row, issues.create_issue, self._issue_data(row)),
            ),
        ]
        if row["status"] in ISSUE_APPROVAL_STATUSES:
            steps.append(
                (
                    datetime.fromisoformat(row["submitted_at"]),
                    user,
                    lambda: self._submit_issue(self.document_ids[row["ref"]], user),
                )
            )
        if row["status"] == "APPROVED":
            manager = row["approved_by"]
            steps.append(
                (
                    datetime.fromisoformat(row["approved_at"]),
                    manager,
                    lambda: issues.approve_issue(
                        self.db, self.document_ids[row["ref"]], self.user_ids[manager]
                    ),
                )
            )
        if row["status"] == "REJECTED":
            manager = row["rejected_by"]
            steps.append(
                (
                    datetime.fromisoformat(row["rejected_at"]),
                    manager,
                    lambda: issues.reject_issue(
                        self.db,
                        self.document_ids[row["ref"]],
                        row["rejection_reason"].strip(),
                        self.user_ids[manager],
                    ),
                )
            )
        return steps

    def _submit_issue(self, issue_id: int, username: str) -> StockIssue:
        """A photo is required before an issue that is not a sale is submitted."""
        issue = issues.get_issue(self.db, issue_id)
        if not issue.attachments:
            issues.add_attachment(
                self.db,
                issue_id,
                placeholder_png(),
                f"{issue.code}-sample.png",
                PLACEHOLDER_CAPTION,
                self.user_ids[username],
            )
        return issues.submit_issue(self.db, issue_id)

    def _receipt_data(self, row: dict[str, Any]) -> GoodsReceiptCreate:
        return GoodsReceiptCreate(
            supplier_id=self.supplier_ids[row["supplier"]],
            receipt_date=row["receipt_date"],
            note=row.get("note"),
            lines=[
                {
                    "product_id": self.product_ids[line["sku"]],
                    "quantity": _number(line["quantity"]),
                    "unit_price": _number(line["unit_price"]),
                    "note": line.get("note"),
                }
                for line in row["lines"]
            ],
        )

    def _issue_data(self, row: dict[str, Any]) -> StockIssueCreate:
        return StockIssueCreate(
            issue_type=row["issue_type"],
            issue_date=row["issue_date"],
            reason=row.get("reason"),
            note=row.get("note"),
            lines=[
                {
                    "product_id": self.product_ids[line["sku"]],
                    "quantity": _number(line["quantity"]),
                    "selling_price": _number(line.get("selling_price")),
                }
                for line in row["lines"]
            ],
        )

    def _create(self, row: dict[str, Any], create: Callable, data: Any) -> Any:
        document = create(self.db, data, self.user_ids[row["created_by"]])
        self.document_ids[row["ref"]] = document.id
        self.codes[row["ref"]] = document.code
        return document

    def _adjust(self, row: dict[str, Any]) -> Any:
        data = StockAdjustmentCreate(
            count_id=self.document_ids[row["count_ref"]],
            reason=row["reason"],
            adjustment_date=row.get("adjustment_date"),
        )
        adjustment = adjustments.create_adjustment(self.db, data, self.user_ids[row["created_by"]])
        self.codes[row["ref"]] = adjustment.code
        return adjustment

    # ---- statuses
    def _status_steps(self, end: datetime) -> list[Step]:
        steps: list[Step] = []
        for section, key, ids, set_status in (
            ("products", "sku", self.product_ids, products.set_product_status),
            ("suppliers", "name", self.supplier_ids, suppliers.set_supplier_status),
            ("categories", "name", self.category_ids, categories.set_category_status),
        ):
            for row in self.data[section]:
                if row.get("status", "ACTIVE") == "INACTIVE":
                    steps.append(
                        (
                            end,
                            self.manager,
                            lambda i=ids[row[key]], f=set_status: f(
                                self.db, i, RecordStatus.INACTIVE
                            ),
                        )
                    )
        for row in self.data["users"]:
            if row.get("status") == "LOCKED" and row["username"] not in self.skipped_users:
                steps.append(
                    (
                        end,
                        self.admin,
                        lambda name=row["username"]: users.update_user(
                            self.db,
                            self.user_ids[name],
                            UserUpdate(status="LOCKED"),
                            self.db.get(User, self.user_ids[self.admin]),
                        ),
                    )
                )
        return steps


def load_sample_data(db: Session, data: dict[str, Any], password: str) -> SampleDataLoader:
    validate(data)
    check_empty(db)
    loader = SampleDataLoader(db, data, password)
    loader.run()
    verify(db)
    return loader


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Load the sample data into the database.")
    parser.add_argument("path", nargs="?", type=Path, default=DEFAULT_PATH)
    parser.add_argument(
        "--reset", action="store_true", help="first delete ALL users and data (asks to confirm)"
    )
    args = parser.parse_args(argv)
    path: Path = args.path
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        validate(data)  # before --reset: a bad file must not cost the current data
    except (OSError, ValueError) as exc:
        print(f"Error: cannot read {path}: {exc}", file=sys.stderr)
        return 1
    except SampleDataError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    print(f"Load sample data from {path}")
    if args.reset:
        answer = input("This deletes ALL users and data in the database. Type RESET to go on: ")
        if answer.strip() != "RESET":
            print("Cancelled: nothing was changed.")
            return 1
    password = getpass.getpass("Password for every sample user (typing is hidden): ")
    if len(password) < MIN_PASSWORD_LENGTH:
        print(f"Error: password must be at least {MIN_PASSWORD_LENGTH} characters", file=sys.stderr)
        return 1
    if password != getpass.getpass("Repeat password: "):
        print("Error: passwords do not match", file=sys.stderr)
        return 1

    with SessionLocal() as db:
        try:
            if args.reset:
                reset_database(db)
            loader = load_sample_data(db, data, password)
        except SampleDataError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1
        except AppError as exc:
            # A service refused a step: the steps before it are already saved.
            print(f"Error while loading: {exc.message} {exc.details or ''}", file=sys.stderr)
            print("The database is partly loaded: run again with --reset.", file=sys.stderr)
            return 1

    skipped = ", ".join(loader.skipped_users) or "none"
    print(f"Users: {len(loader.user_ids)} (already existed, password unchanged: {skipped})")
    print(
        f"Categories: {len(loader.category_ids)}, suppliers: {len(loader.supplier_ids)}, "
        f"products: {len(loader.product_ids)}"
    )
    print("Documents (file ref -> number in the system):")
    for ref, code in loader.codes.items():
        print(f"  {ref} -> {code}")
    print("Done. Sample users log in with the password you typed.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
