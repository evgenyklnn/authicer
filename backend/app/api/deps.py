from collections.abc import Callable
from datetime import datetime, timezone
from typing import Annotated
from fastapi import Cookie, Depends, Header
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.core.security import (
    get_id_from_token,
    get_session_id_from_token,
)
from app.api.device_auth import resolve_user_composite_api_key
from app.core.user_access import ensure_user_not_banned
from app.db.session import get_db
from app.models.key import ApiKey
from app.models.session import UserSession
from app.models.user import User, UserRole

DbSession = Annotated[Session, Depends(get_db)]

_bearer = HTTPBearer(auto_error=False)
_ACCESS_COOKIE = "authicer_access"


def get_current_user(
    db: DbSession,
    creds: HTTPAuthorizationCredentials | None = Depends(_bearer),
    access_cookie: str | None = Cookie(default=None, alias=_ACCESS_COOKIE),
) -> User:
    """Resolve active authenticated user from cookie or Authorization Bearer token.
    """
    token: str | None = None
    if access_cookie:
        token = access_cookie
    elif creds is not None and creds.scheme.lower() == "bearer":
        token = creds.credentials

    if not token:
        raise AppError("UNAUTHORIZED", "Missing access token.", 401)

    user_id = get_id_from_token(token)
    if user_id is None:
        raise AppError("INVALID_TOKEN", "Invalid or expired token.", 401)

    session_id = get_session_id_from_token(token)
    if session_id is None:
        raise AppError("INVALID_TOKEN", "Token missing session id.", 401)

    sess = db.get(UserSession, session_id)
    if sess is None or sess.user_id != user_id:
        raise AppError("UNAUTHORIZED", "Session is invalid.", 401)
    if sess.revoked_at is not None:
        raise AppError("UNAUTHORIZED", "Session revoked.", 401)
    if sess.expires_at <= datetime.now(timezone.utc):
        raise AppError("UNAUTHORIZED", "Session expired.", 401)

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


def get_user_from_bearer_session(db: Session, authorization: str) -> User:
    """Validate Authorization Bearer as a non-revoked user session (no cookie fallback)."""
    if not authorization.startswith("Bearer "):
        raise AppError("UNAUTHORIZED", "Bearer token required.", 401)
    token = authorization[7:]
    user_id = get_id_from_token(token)
    if user_id is None:
        raise AppError("INVALID_TOKEN", "Invalid or expired token.", 401)
    session_id = get_session_id_from_token(token)
    if session_id is None:
        raise AppError("INVALID_TOKEN", "Token missing session id.", 401)
    sess = db.get(UserSession, session_id)
    if sess is None or sess.user_id != user_id:
        raise AppError("UNAUTHORIZED", "Session is invalid.", 401)
    if sess.revoked_at is not None:
        raise AppError("UNAUTHORIZED", "Session revoked.", 401)
    if sess.expires_at <= datetime.now(timezone.utc):
        raise AppError("UNAUTHORIZED", "Session expired.", 401)
    user = db.get(User, user_id)
    if user is None:
        raise AppError("USER_NOT_FOUND", "User not found.", 401)
    should_reset_ban = ensure_user_not_banned(user.is_active, user.ban_until)
    if should_reset_ban:
        user.is_active = True
        user.ban_until = None
        db.commit()
    return user


def require_role(role: UserRole | str) -> Callable[[CurrentUser], User]:
    required_role = UserRole(role)

    def dependency(user: CurrentUser) -> User:
        if user.role != required_role:
            raise AppError("FORBIDDEN", "You do not have permission to access this resource.", 403)
        return user

    return dependency


def get_api_key_from_headers(
    db: DbSession,
    x_api_key: str | None = Header(default=None, alias="X-Api-Key"),
) -> ApiKey:
    """
    Resolve user composite API key from X-Api-Key (no SPA shortcut).
    Format: {name}_{public_id}_{secret_hex}
    """
    if not x_api_key or not str(x_api_key).strip():
        raise AppError("API_KEY_REQUIRED", "Missing X-Api-Key header.", 401)
    return resolve_user_composite_api_key(db, str(x_api_key).strip())


ApiKeyAuth = Annotated[ApiKey, Depends(get_api_key_from_headers)]
