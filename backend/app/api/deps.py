from collections.abc import Callable
from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.core.security import get_id_from_token
from app.core.user_access import ensure_user_not_banned
from app.db.session import get_db
from app.models.user import User, UserRole

DbSession = Annotated[Session, Depends(get_db)]

_bearer = HTTPBearer(auto_error=False)


def get_current_user(
    db: DbSession,
    creds: HTTPAuthorizationCredentials | None = Depends(_bearer),
) -> User:
    """Resolve active authenticated user from Authorization Bearer token.
    """
    if creds is None or creds.scheme.lower() != "bearer":
        raise AppError("UNAUTHORIZED", "Missing bearer token.", 401)

    user_id = get_id_from_token(creds.credentials)
    if user_id is None:
        raise AppError("INVALID_TOKEN", "Invalid or expired token.", 401)

    user = db.get(User, user_id)
    if user is None:
        raise AppError("USER_NOT_FOUND", "User not found.", 401)

    should_reset_ban = ensure_user_not_banned(user.is_active, user.ban_until)
    if should_reset_ban:
        user.is_active = True
        user.ban_until = None
        db.commit()

    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_role(role: UserRole | str) -> Callable[[CurrentUser], User]:
    required_role = UserRole(role)

    def dependency(user: CurrentUser) -> User:
        if user.role != required_role:
            raise AppError("FORBIDDEN", "You do not have permission to access this resource.", 403)
        return user

    return dependency
