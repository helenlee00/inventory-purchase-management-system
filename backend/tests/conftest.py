import base64
import os
from collections.abc import Callable, Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

# Tests must not depend on a developer's .env: give them their own secret.
os.environ.setdefault("JWT_SECRET_KEY", "test-only-secret-key-not-for-production-0123456789")

from warehouse_inventory_backend.core.database import Base, get_db  # noqa: E402
from warehouse_inventory_backend.core.security import hash_password  # noqa: E402
from warehouse_inventory_backend.main import app  # noqa: E402
from warehouse_inventory_backend.modules.users.models import Permission, Role, User  # noqa: E402
from warehouse_inventory_backend.modules.warehouses.models import (  # noqa: E402
    DEFAULT_WAREHOUSE_NAME,
    Warehouse,
)

# A real 1x1 PNG, used as the evidence photo of stock issues.
TINY_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII="
)

# Same roles and permissions as the seed migration.
ROLE_PERMISSIONS = {
    "WH": ["INVENTORY_VIEW", "GOODS_RECEIPT_MANAGE", "STOCK_ISSUE_MANAGE", "STOCK_COUNT_MANAGE"],
    "MGR": [
        "INVENTORY_VIEW",
        "MASTER_DATA_MANAGE",
        "STOCK_ADJUST",
        "REPORT_VIEW",
        "STOCK_ISSUE_APPROVE",
    ],
    "ADM": ["USER_MANAGE", "AUDIT_LOG_VIEW"],
}


@pytest.fixture
def client() -> Iterator[TestClient]:
    """App without a database - enough for endpoints that never touch it."""
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def session_factory() -> Iterator[sessionmaker[Session]]:
    """A fresh in-memory SQLite database per test, with roles and permissions seeded."""
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    with factory() as db:
        permissions = {
            code: Permission(code=code, name=code)
            for codes in ROLE_PERMISSIONS.values()
            for code in codes
        }
        for role_code, codes in ROLE_PERMISSIONS.items():
            db.add(
                Role(code=role_code, name=role_code, permissions=[permissions[c] for c in codes])
            )
        db.add(Warehouse(name=DEFAULT_WAREHOUSE_NAME))  # created by a migration in real DBs
        db.commit()

    yield factory
    engine.dispose()


@pytest.fixture
def api(session_factory: sessionmaker[Session]) -> Iterator[TestClient]:
    """App wired to the test database."""

    def override_get_db() -> Iterator[Session]:
        with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def make_user(session_factory: sessionmaker[Session]) -> Callable[..., User]:
    """Insert a user directly in the database."""

    def _make_user(
        username: str,
        password: str = "Secret123",
        role: str = "ADM",
        must_change_password: bool = False,
        status: str = "ACTIVE",
    ) -> User:
        with session_factory() as db:
            user = User(
                username=username,
                full_name=username.title(),
                password_hash=hash_password(password),
                role=db.scalar(select(Role).where(Role.code == role)),
                must_change_password=must_change_password,
                status=status,
            )
            db.add(user)
            db.commit()
            return user

    return _make_user


@pytest.fixture
def login(api: TestClient) -> Callable[[str, str], dict[str, str]]:
    """Log in and return the Authorization header for the next requests."""

    def _login(username: str, password: str = "Secret123") -> dict[str, str]:
        response = api.post("/api/v1/auth/login", json={"username": username, "password": password})
        assert response.status_code == 200, response.text
        return {"Authorization": f"Bearer {response.json()['access_token']}"}

    return _login


@pytest.fixture
def attach_photo(api: TestClient) -> Callable[..., dict]:
    """Attach an evidence photo to a draft stock issue; returns the attachment."""

    def _attach(
        issue_id: int, headers: dict[str, str], data: bytes = TINY_PNG, name: str = "goods.png"
    ) -> dict:
        response = api.post(
            f"/api/v1/stock-issues/{issue_id}/attachments",
            headers=headers,
            files={"file": (name, data, "image/png")},
        )
        assert response.status_code == 201, response.text
        return response.json()

    return _attach
