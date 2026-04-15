from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.core.security import create_access_token, hash_password, verify_password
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
