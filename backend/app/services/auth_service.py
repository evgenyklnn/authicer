from secrets import token_urlsafe

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from pyotp import TOTP

from app.core.exceptions import AppError
from app.core.security import create_access_token, hash_password, verify_password, get_id_from_token
from app.models.user import User
from app.schemas.auth import LoginRequest, RegisterRequest

# register user with email and password and return User model
def register_user(db: Session, data: RegisterRequest) -> User:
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
    return user

# login user with email and password and return JWT or raise AppError 401 with the same text (anti user-enumeration)
def login_user(db: Session, data: LoginRequest) -> tuple[str, str]:
    token = try_login_token(db, data.email, data.password)
    if token is None:
        raise AppError(
            "INVALID_CREDENTIALS",
            "Invalid email or password.",
            401,
        )
    return token

# try to login user with email and password and return JWT or None if user not found or password is incorrect
def try_login_token(db: Session, email: str, password: str) -> tuple[str, str] | None:
    email_norm = str(email).lower().strip()
    user = db.scalars(select(User).where(User.email == email_norm)).first()
    if user is None:
        return None
    if not user.password_hash:
        return None
    if not user.is_active:
        return None
    if not verify_password(password, user.password_hash):
        return None
    if user.two_factor_enabled:
        token_type = "refresh"
    else:
        token_type = "bearer"
    return create_access_token(user.id, user.email), token_type

# setup TOTP for existing user, return URL to add to authenticator app,
# or raise AppError if user not found or TOTP already setup
def register_totp(db: Session, access_token: str) -> tuple[str, str]:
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
    user.totp_secret = totp_secret
    user.two_factor_enabled = True
    db.add(user)
    db.commit()
    db.refresh(user)
    return TOTP(totp_secret).provisioning_uri(name=user.email, issuer_name="Authicer"), create_access_token(user.id, user.email)

# verify TOTP code for existing user, return JWT if code is correct and TOTP is setup,
# or raise AppError if user not found or TOTP not setup or code is incorrect
def verify_totp_code(db: Session, refresh_token: str, code: str) -> str:
    user_id = get_id_from_token(refresh_token)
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
            400,
        )
    return create_access_token(user.id, user.email)
