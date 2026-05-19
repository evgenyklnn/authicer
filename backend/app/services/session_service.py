import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import AppError
from app.core.security import create_access_token
from app.models.session import UserSession
from app.models.user import User


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _hash_refresh_token(token: str) -> bytes:
    # Pepper prevents rainbow-table style attacks if DB leaks.
    pepper = settings.jwt_secret_key
    return hashlib.sha256((pepper + ":" + token).encode("utf-8")).digest()


def create_user_session(
    db: Session,
    *,
    user_id: UUID,
    ip: str | None,
    user_agent: str | None,
    ttl_days: int = 30,
    device_id: UUID | None = None,
) -> tuple[UserSession, str]:
    refresh_token = secrets.token_urlsafe(48)
    token_hash = _hash_refresh_token(refresh_token)

    now = _utc_now()
    sess = UserSession(
        user_id=user_id,
        refresh_token_hash=token_hash,
        created_at=now,
        expires_at=now + timedelta(days=ttl_days),
        last_used_at=now,
        ip=ip,
        user_agent=user_agent,
        device_id=device_id,
    )
    db.add(sess)
    db.commit()
    db.refresh(sess)
    return sess, refresh_token


def get_session_by_refresh_token(db: Session, refresh_token: str) -> UserSession | None:
    token_hash = _hash_refresh_token(refresh_token)
    return db.scalars(select(UserSession).where(UserSession.refresh_token_hash == token_hash)).first()


def is_session_active(sess: UserSession) -> bool:
    now = _utc_now()
    if sess.revoked_at is not None:
        return False
    if sess.expires_at <= now:
        return False
    return True


def touch_session(db: Session, sess: UserSession, *, ip: str | None, user_agent: str | None) -> None:
    sess.last_used_at = _utc_now()
    if ip is not None:
        sess.ip = ip
    if user_agent is not None:
        sess.user_agent = user_agent
    db.add(sess)
    db.commit()


ACCESS_COOKIE = "authicer_access"
REFRESH_COOKIE = "authicer_refresh"


def _cookie_secure() -> bool:
    """Secure cookies on HTTPS prod (COOKIE_SECURE) or when OAuth callback is HTTPS."""
    if settings.cookie_secure:
        return True
    return settings.oauth_callback_url.strip().lower().startswith("https://")


def set_login_cookies(
    response,
    *,
    access_token: str,
    refresh_token: str,
    secure: bool | None = None,
) -> None:
    use_secure = _cookie_secure() if secure is None else secure
    response.set_cookie(
        key=ACCESS_COOKIE,
        value=access_token,
        httponly=True,
        samesite="lax",
        secure=use_secure,
        path="/",
        max_age=settings.jwt_expire_minutes * 60,
    )
    response.set_cookie(
        key=REFRESH_COOKIE,
        value=refresh_token,
        httponly=True,
        samesite="lax",
        secure=use_secure,
        path="/",
        max_age=60 * 60 * 24 * 30,
    )


def set_access_cookie(response, *, access_token: str) -> None:
    response.set_cookie(
        key=ACCESS_COOKIE,
        value=access_token,
        httponly=True,
        samesite="lax",
        secure=_cookie_secure(),
        path="/",
        max_age=settings.jwt_expire_minutes * 60,
    )


def clear_auth_cookies(response) -> None:
    response.delete_cookie(key=ACCESS_COOKIE, path="/")
    response.delete_cookie(key=REFRESH_COOKIE, path="/")


def validate_refresh_and_get_user(
    db: Session,
    *,
    refresh_token: str,
    ip: str | None,
    user_agent: str | None,
) -> User:
    sess = get_session_by_refresh_token(db, refresh_token)
    if sess is None or not is_session_active(sess):
        raise AppError("UNAUTHORIZED", "Session is invalid or expired.", 401)

    user = db.get(User, sess.user_id)
    if user is None:
        raise AppError("UNAUTHORIZED", "User not found.", 401)

    touch_session(db, sess, ip=ip, user_agent=user_agent)
    return user


def validate_refresh_and_get_session_and_user(
    db: Session,
    *,
    refresh_token: str,
    ip: str | None,
    user_agent: str | None,
) -> tuple[UserSession, User]:
    sess = get_session_by_refresh_token(db, refresh_token)
    if sess is None or not is_session_active(sess):
        raise AppError("UNAUTHORIZED", "Session is invalid or expired.", 401)

    user = db.get(User, sess.user_id)
    if user is None:
        raise AppError("UNAUTHORIZED", "User not found.", 401)

    touch_session(db, sess, ip=ip, user_agent=user_agent)
    return sess, user


def create_login_session_and_tokens(
    db: Session,
    *,
    user: User,
    ip: str | None,
    user_agent: str | None,
) -> tuple[str, str]:
    sess, refresh_token = create_user_session(db, user_id=user.id, ip=ip, user_agent=user_agent)
    access_token = create_access_token(user.id, user.email, user.role, session_id=sess.id)
    return access_token, refresh_token


def revoke_session_by_refresh_token(db: Session, *, refresh_token: str) -> bool:
    sess = get_session_by_refresh_token(db, refresh_token)
    if sess is None:
        return False
    if sess.revoked_at is None:
        sess.revoked_at = _utc_now()
        db.add(sess)
        db.commit()
    return True


def list_user_sessions(db: Session, *, user_id: UUID) -> list[UserSession]:
    return list(
        db.scalars(
            select(UserSession)
            .where(UserSession.user_id == user_id)
            .order_by(UserSession.created_at.desc())
        ).all()
    )


def revoke_session_by_id(db: Session, *, user_id: UUID, session_id: UUID) -> bool:
    sess = db.get(UserSession, session_id)
    if sess is None or sess.user_id != user_id:
        return False
    if sess.revoked_at is None:
        sess.revoked_at = _utc_now()
        db.add(sess)
        db.commit()
    return True

