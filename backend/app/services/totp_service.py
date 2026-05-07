from datetime import datetime, timezone
from secrets import token_urlsafe

from sqlalchemy.orm import Session

from pyotp import TOTP, random_base32

from app.models.user import User
from app.core.exceptions import AppError
from app.core.user_access import ensure_user_not_banned
from app.core.security import (
    create_access_token, 
    get_id_from_token, 
    hash_password, 
    verify_password
)

def setup_totp(db: Session, access_token: str) -> tuple[str, list[str], str]:
    """
    Setup TOTP for existing user, return URL to add to authenticator app,
    raise AppError if user not found or TOTP already setup
    """
    user_id = get_id_from_token(access_token)
    if user_id is None:
        raise AppError(
            "INVALID_TOKEN",
            "Invalid or expired token.",
            401,
        )
        
    user = db.get(User, user_id)
    if user is None:
        raise AppError(
            "USER_NOT_FOUND",
            "User not found.",
            400,
        )
    should_reset_ban = ensure_user_not_banned(user.is_active, user.ban_until)
    if should_reset_ban:
        user.is_active = True
        user.ban_until = None
        db.commit()
    if user.totp_secret is not None:
        raise AppError(
            "TOTP_ALREADY_SETUP",
            "TOTP is already setup for this user.",
            409,
        )
        
    totp_secret = random_base32(32)
    recovery_codes = [token_urlsafe(16) for _ in range(10)]
    user.totp_secret = totp_secret
    user.two_factor_enabled = True
    user.recovery_codes = [hash_password(code) for code in recovery_codes]
    
    db.add(user)
    db.commit()
    db.refresh(user)
    return (
        TOTP(totp_secret).provisioning_uri(name=user.email, issuer_name="Authicer"),
        recovery_codes, create_access_token(user.id, user.email, user.role)
    )
    
def get_totp_user(db: Session, token: str) -> User:
    """
    Get user from token, 
    raise AppError if token is invalid or expired or user not found or TOTP not setup
    """
    user_id = get_id_from_token(token)
    if user_id is None:
        raise AppError(
            "INVALID_TOKEN",
            "Invalid or expired token.",
            401,
        )
    user = db.get(User, user_id)
    if user is None:
        raise AppError(
            "USER_NOT_FOUND",
            "User not found.",
            400,
        )
    should_reset_ban = ensure_user_not_banned(user.is_active, user.ban_until)
    if should_reset_ban:
        user.is_active = True
        user.ban_until = None
        db.commit()
    if (not user.two_factor_enabled
        or user.totp_secret is None):
        raise AppError(
            "TOTP_NOT_SETUP",
            "TOTP is not set up for this user.",
            400,
        )
    return user

def verify_totp_code(db: Session, refresh_token: str, code: str) -> str:
    """
    Verify TOTP code for existing user, return JWT,
    raise AppError if user not found or TOTP not setup or code is incorrect
    """
    user = get_totp_user(db, refresh_token)
        
    totp = TOTP(user.totp_secret) # pyright: ignore[reportArgumentType]
    if not totp.verify(code):
        raise AppError(
            "INVALID_TOTP_CODE",
            "Invalid TOTP code.",
            401,
        )
    user.last_login_at = datetime.now(timezone.utc)
    db.add(user)
    db.commit()
    db.refresh(user)
    return create_access_token(user.id, user.email, user.role)

def check_recovery_code(user: User, code: str) -> None:
    """
    Check if recovery code is valid. If valid, remove it from the user's recovery codes.
    Raise AppError if the code is invalid or if there are no recovery codes left
    """
    if not user.recovery_codes:
        raise AppError(
            "INVALID_RECOVERY_CODE",
            "Invalid recovery code.",
            401,
        )
    for hashed_code in user.recovery_codes:
        if verify_password(code, hashed_code):
            user.recovery_codes.remove(hashed_code)
            return
    raise AppError(
        "INVALID_RECOVERY_CODE",
        "Invalid recovery code.",
        401,
    )


def recover_totp(db: Session, refresh_token: str, code: str) -> tuple[str, bool]:
    """
    Recover TOTP for existing user, return access token and TOTP enabled status,
    or raise AppError if user not found or TOTP not setup or code is incorrect
    """
    user = get_totp_user(db, refresh_token)
        
    check_recovery_code(user, code) # raises AppError if code is invalid
    
    # no codes left, disable TOTP
    if not user.recovery_codes:
        user.two_factor_enabled = False
        user.totp_secret = None
        user.recovery_codes = None
    
    user.last_login_at = datetime.now(timezone.utc)
    db.add(user)
    db.commit()
    db.refresh(user)
    return create_access_token(user.id, user.email, user.role), user.two_factor_enabled

def disable_totp(db: Session, access_token: str, code: str) -> None:
    """
    disable TOTP for existing user,
    raise AppError if user not found or TOTP not setup or code is incorrect
    """
    user = get_totp_user(db, access_token)
        
    check_recovery_code(user, code) # raises AppError if code is invalid
        
    user.two_factor_enabled = False
    user.totp_secret = None
    user.recovery_codes = None
    db.add(user)
    db.commit()
