from collections.abc import Callable
from typing import Annotated

import jwt
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from warehouse_inventory_backend.common.exceptions import ForbiddenError, UnauthorizedError
from warehouse_inventory_backend.core.database import DbSession
from warehouse_inventory_backend.core.security import decode_access_token
from warehouse_inventory_backend.modules.users.models import User, UserStatus

# Reads "Authorization: Bearer <token>" and adds the "Authorize" button to Swagger.
bearer_scheme = HTTPBearer(auto_error=False)


class PasswordChangeRequiredError(ForbiddenError):
    code = "PASSWORD_CHANGE_REQUIRED"
    message = "You must change your temporary password first"


def get_current_user(
    db: DbSession,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
) -> User:
    """The user behind the token. Locked or deleted users are rejected on every request."""
    if credentials is None:
        raise UnauthorizedError("Not authenticated")
    try:
        user_id = int(decode_access_token(credentials.credentials)["sub"])
    except (jwt.InvalidTokenError, ValueError):
        raise UnauthorizedError("Invalid or expired token") from None

    user = db.get(User, user_id)
    if user is None or user.status != UserStatus.ACTIVE:
        raise UnauthorizedError("Invalid or expired token")
    db.info["actor_id"] = user.id  # record_audit() logs changes under this user
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def get_active_user(user: CurrentUser) -> User:
    """Like CurrentUser, but blocks accounts that still have a temporary password."""
    if user.must_change_password:
        raise PasswordChangeRequiredError()
    return user


ActiveUser = Annotated[User, Depends(get_active_user)]


def require_permission(permission: str) -> Callable[[User], User]:
    """Use as `Depends(require_permission("USER_MANAGE"))` on a route or a router."""

    def checker(user: ActiveUser) -> User:
        if permission not in user.permission_codes:
            raise ForbiddenError("You do not have permission to perform this action")
        return user

    return checker
