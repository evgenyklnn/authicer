import logging
from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.core.security import create_access_token, hash_password, verify_password, get_id_from_token
from app.core.user_access import ensure_user_not_banned
from app.models.user import User
from app.schemas.auth import LoginRequest, RegisterRequest
from app.services.ip_service import get_ip_address, save_user_ip
from app.services.notify_service import IncidentType, NotificationType, notify
from app.services.admin_service import admin_ban_user

logger = logging.getLogger(__name__)

signin_attemps = {}


def _mark_user_logged_in(db: Session, user: User) -> None:
    user.last_login_at = datetime.now(timezone.utc)
    db.add(user)
    db.commit()
    db.refresh(user)


def _safe_notify(
    db: Session,
    message: str,
    notify_type: NotificationType,
    user_id: UUID,
    incident_type: IncidentType,
    details: dict | str,
) -> None:
    """Best-effort notifications: never break auth flow if notify pipeline fails."""
    try:
        notify(db, message, notify_type, user_id, incident_type, details)
    except Exception as exc:
        logger.warning("notify_failed: %s", type(exc).__name__)

# register user with email and password and return User model
def register_user(db: Session, data: RegisterRequest, ip: str) -> User:
    email_norm = str(data.email).lower().strip()
    user = User(
        email=email_norm,
        password_hash=hash_password(data.password),
    )
    db.add(user)
    try:
        db.commit()
        db.refresh(user)
    except IntegrityError:
        db.rollback()
        raise AppError(
            "USER_ALREADY_EXISTS",
            "User with this email already exists.",
            409,
        ) from None

    save_user_ip(db, user.id, ip)
    _safe_notify(db, "New user registered", NotificationType.ADMIN, user.id, IncidentType.ACCOUNT_REGISTER, {"email": user.email})
    return user

# login user with email and password and return JWT or raise AppError 401 with the same text (anti user-enumeration)
def login_user(db: Session, data: LoginRequest, ip: str) -> tuple[str, str]:
    user, token_type = authenticate_user(db, data, ip)
    token = create_access_token(user.id, user.email, user.role)
    user_id = get_id_from_token(token=token)
    if user_id is not None:
        save_user_ip(db, user_id, ip)
    return token, token_type


def authenticate_user(db: Session, data: LoginRequest, ip: str) -> tuple[User, str]:
    """Validate credentials and return (User, token_type)."""
    user, token_type = try_login_user(db, str(data.email), data.password, ip)
    if user is None:
        raise AppError(
            "INVALID_CREDENTIALS",
            "Invalid email or password.",
            401,
        )
    return user, token_type


# try to login user with email and password and return User or None if user not found or password is incorrect
def try_login_user(db: Session, email: str, password: str, ip: str) -> tuple[User | None, str]:
    email_norm = str(email).lower().strip()
    user = db.scalars(select(User).where(User.email == email_norm)).first()
    if user is None:    
        return None, "bearer"

    should_reset_ban = ensure_user_not_banned(user.is_active, user.ban_until)
    if should_reset_ban:
        user.is_active = True
        user.ban_until = None
        db.add(user)
        db.commit()
        db.refresh(user)
    
    if (user.id not in signin_attemps):
        signin_attemps.setdefault(user.id, 0)
    signin_attemps[user.id] += 1
    
    if (signin_attemps[user.id] > 5):
        _safe_notify(db, "More than 5 login attempts", NotificationType.WARNING, user.id, IncidentType.EXCESSIVE_LOGIN_ATTEMPTS, "You are blocked for 10 minutes")
        admin_ban_user(db, user.id, "More than 5 login attempts", "More than 5 login attempts. You are blocked for 10 minutes", 10, True)
        
    if (signin_attemps[user.id] > 10):
        _safe_notify(db, "More than 5 login attempts", NotificationType.WARNING, user.id, IncidentType.EXCESSIVE_LOGIN_ATTEMPTS, "You are blocked for 30 minutes")
        admin_ban_user(db, user.id, "More than 5 login attempts", "More than 5 login attempts. You are blocked for 30 minutes", 30, True)
        signin_attemps[user.id] = 0

    if not user.password_hash:
        return None, "bearer"
    if not verify_password(password, user.password_hash):
        return None, "bearer"
    ip_address = get_ip_address(db, user.id)
    if ip_address and ip_address != ip:
        _safe_notify(db, "Login from new IP address", NotificationType.WARNING, user.id, IncidentType.ACCOUNT_LOCKOUT, {"old_ip": ip_address, "new_ip": ip})
        save_user_ip(db, user.id, ip)
    if user.two_factor_enabled:
        token_type = "refresh"
    else:
        token_type = "bearer"
        _mark_user_logged_in(db, user)
    return user, token_type
