from secrets import token_urlsafe

from sqlalchemy.orm import Session

from pyotp import TOTP

from app.models.user import User
from app.core.exceptions import AppError
from app.core.security import (
    create_access_token, 
    get_id_from_token, 
    hash_password, 
    verify_password
)

# setup TOTP for existing user, return URL to add to authenticator app,
# or raise AppError if user not found or TOTP already setup
def setup_totp(db: Session, access_token: str) -> tuple[str, list[str], str]:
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
    if user.totp_secret is not None:
        raise AppError(
            "TOTP_ALREADY_SETUP",
            "TOTP is already setup for this user.",
            409,
        )
        
    totp_secret = token_urlsafe(32)
    recovery_codes = [token_urlsafe(16) for _ in range(10)]
    user.totp_secret = totp_secret
    user.two_factor_enabled = True
    user.recovery_codes = [hash_password(code) for code in recovery_codes]
    
    db.add(user)
    db.commit()
    db.refresh(user)
    return (
        TOTP(totp_secret).provisioning_uri(name=user.email, issuer_name="Authicer"),
        recovery_codes, create_access_token(user.id, user.email)
    )

# verify TOTP code for existing user, return JWT,
# or raise AppError if user not found or TOTP not setup or code is incorrect
def verify_totp_code(db: Session, refresh_token: str, code: str) -> str:
    user_id = get_id_from_token(refresh_token)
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
    if user.totp_secret is None:
        raise AppError(
            "TOTP_NOT_SETUP",
            "TOTP is not set up for this user.",
            400,
        )
        
    totp = TOTP(user.totp_secret)
    if not totp.verify(code):
        raise AppError(
            "INVALID_TOTP_CODE",
            "Invalid TOTP code.",
            401,
        )
    return create_access_token(user.id, user.email)

# recover TOTP for existing user, return access token and TOTP enabled status,
# or raise AppError if user not found or TOTP not setup or code is incorrect
def recover_totp(db: Session, refresh_token: str, code: str) -> tuple[str, bool]:
    user_id = get_id_from_token(refresh_token)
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
    if not user.two_factor_enabled:
        raise AppError(
            "TOTP_NOT_SETUP",
            "TOTP is not set up for this user.",
            400,
        )
    if not user.recovery_codes:
        raise AppError(
            "INVALID_RECOVERY_CODE",
            "Invalid recovery code.",
            401,
        )

    #search for matching code 
    used_code_index = None
    for i, hashed_code in enumerate(user.recovery_codes):
        if verify_password(code, hashed_code):
            used_code_index = i
            break
    if used_code_index is None:
        # no matching code found
        raise AppError(
            "INVALID_RECOVERY_CODE",
            "Invalid recovery code.",
            401,
        )
    # remove used code
    user.recovery_codes.pop(used_code_index)
    
    # no codes left, disable TOTP
    if not user.recovery_codes:
        user.two_factor_enabled = False
        user.totp_secret = None
        user.recovery_codes = None
    
    db.add(user)
    db.commit()
    return create_access_token(user.id, user.email), user.two_factor_enabled
