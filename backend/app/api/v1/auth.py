from fastapi import APIRouter, Request, Response

from app.api.deps import DbSession
from app.core.exceptions import AppError
from app.core.security import create_access_token
from app.schemas.auth import LoginRequest, LoginResponse, RegisterRequest, RegisterResponse
from app.services.auth_service import authenticate_user, register_user
from app.services.session_service import (
    clear_auth_cookies,
    create_login_session_and_tokens,
    revoke_session_by_refresh_token,
    set_access_cookie,
    set_login_cookies,
    validate_refresh_and_get_session_and_user,
)

router = APIRouter()


def get_ip(request: Request) -> str:
    """Extract client IP from X-Forwarded-For or direct client socket."""
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        ip = forwarded.split(",")[0].strip()
    else:
        ip = request.client.host
    return ip


@router.post("/register", response_model=RegisterResponse, status_code=201)
def register(body: RegisterRequest, db: DbSession, request: Request) -> RegisterResponse:
    """Register user with email/password and return created user payload."""
    user = register_user(db, body, get_ip(request=request))
    return RegisterResponse(id=user.id, email=user.email)


@router.post("/login", response_model=LoginResponse)
def login(body: LoginRequest, db: DbSession, request: Request, response: Response) -> LoginResponse:
    """Authenticate user and return access token + token type."""
    user, token_type = authenticate_user(db, body, get_ip(request))

    # For 2FA flows token_type may be "refresh" (legacy behavior); don't set cookies there yet.
    if token_type == "bearer":
        access_token, refresh_token = create_login_session_and_tokens(
            db,
            user=user,
            ip=get_ip(request),
            user_agent=request.headers.get("user-agent"),
        )
        set_login_cookies(response, access_token=access_token, refresh_token=refresh_token)
        return LoginResponse(access_token=access_token, token_type=token_type)

    # 2FA: legacy flow returns token placeholder in JSON, cookies are not set.
    token_placeholder = create_access_token(user.id, user.email, user.role)
    return LoginResponse(access_token=token_placeholder, token_type=token_type)


@router.post("/refresh", status_code=204)
def refresh(db: DbSession, request: Request, response: Response) -> None:
    refresh_token = request.cookies.get("authicer_refresh")
    if not refresh_token:
        raise AppError("UNAUTHORIZED", "Missing refresh token.", 401)

    sess, user = validate_refresh_and_get_session_and_user(
        db,
        refresh_token=refresh_token,
        ip=get_ip(request),
        user_agent=request.headers.get("user-agent"),
    )

    access_token = create_access_token(user.id, user.email, user.role, session_id=sess.id)
    set_access_cookie(response, access_token=access_token)

    return None


@router.post("/logout", status_code=204)
def logout(db: DbSession, request: Request, response: Response) -> None:
    refresh_token = request.cookies.get("authicer_refresh")
    if refresh_token:
        revoke_session_by_refresh_token(db, refresh_token=refresh_token)
    clear_auth_cookies(response)
    return None
