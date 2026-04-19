from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.core.security import get_id_from_token
from app.db.session import get_db
from app.models.user import User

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
    if user is None or not user.is_active:
        raise AppError("USER_NOT_FOUND", "User not found.", 401)
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]
