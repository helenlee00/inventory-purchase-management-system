"""Create the first ADM account. There is no sign-up page (FR-002), so the very
first administrator is created from the command line.

Usage (from backend/):  uv run python -m warehouse_inventory_backend.scripts.create_admin
"""

import getpass
import re
import sys

from sqlalchemy import select
from sqlalchemy.orm import Session

from warehouse_inventory_backend.core.database import SessionLocal
from warehouse_inventory_backend.core.security import MIN_PASSWORD_LENGTH, hash_password
from warehouse_inventory_backend.modules.users.models import Role, User
from warehouse_inventory_backend.modules.users.schemas import USERNAME_PATTERN


def create_admin(db: Session, username: str, full_name: str, password: str) -> User:
    username = username.strip().lower()
    full_name = full_name.strip()
    if not username or not full_name:
        raise ValueError("Username and full name are required")
    if not re.fullmatch(USERNAME_PATTERN, username):
        raise ValueError("Username must be 3-50 characters: a-z, 0-9, dot, underscore or hyphen")
    if len(password) < MIN_PASSWORD_LENGTH:
        raise ValueError(f"Password must be at least {MIN_PASSWORD_LENGTH} characters")
    if db.scalar(select(User.id).where(User.username == username)) is not None:
        raise ValueError(f"Username '{username}' already exists")
    role = db.scalar(select(Role).where(Role.code == "ADM"))
    if role is None:
        raise ValueError("Role ADM not found - run `uv run alembic upgrade head` first")

    user = User(
        username=username,
        full_name=full_name,
        password_hash=hash_password(password),
        role=role,
        must_change_password=False,  # the admin chose this password themselves
    )
    db.add(user)
    db.commit()
    return user


def main() -> int:
    print("Create the first administrator account")
    username = input("Username: ")
    full_name = input("Full name: ")
    password = getpass.getpass("Password (typing is hidden): ")
    if password != getpass.getpass("Repeat password: "):
        print("Error: passwords do not match", file=sys.stderr)
        return 1

    try:
        with SessionLocal() as db:
            user = create_admin(db, username, full_name, password)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    print(f"Created ADM account '{user.username}' (id {user.id})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
