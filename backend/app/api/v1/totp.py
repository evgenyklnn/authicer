from fastapi import APIRouter, Request, Response

from app.api.deps import DbSession
from app.core.exceptions import AppError
from app.core.security import get_id_from_token
from app.models.user import User
from app.schemas.totp import (
    TotpDisableRequest,
    TotpRecoverRequest, TotpRecoverResponse,
    TotpSetupRequest, TotpSetupResponse,
    TotpVerifyRequest, TotpVerifyResponse,
)
from app.services.totp_service import disable_totp, recover_totp, setup_totp, verify_totp_code
from app.services.session_service import create_login_session_and_tokens, set_login_cookies

router = APIRouter()


@router.post("/totp-setup", response_model=TotpSetupResponse)
def totp_setup(body: TotpSetupRequest, db: DbSession) -> TotpSetupResponse:
    """Generate TOTP secret and recovery codes for authenticated user."""
    url, reserve_codes, refresh_token = setup_totp(db, body.access_token)
    return TotpSetupResponse(totp_url=url, refresh_token=refresh_token, reserve_codes=reserve_codes)


@router.post("/totp-verify", response_model=TotpVerifyResponse)
def totp_verify(body: TotpVerifyRequest, db: DbSession, request: Request, response: Response) -> TotpVerifyResponse:
    """Verify one-time code and exchange refresh-like token to access token."""
    token = verify_totp_code(db, body.refresh_token, body.code)
    user_id = get_id_from_token(token)
    user = db.get(User, user_id) if user_id else None
    if user is None:
        raise AppError("USER_NOT_FOUND", "User not found.", 401)
    access_token, refresh_token = create_login_session_and_tokens(
        db,
        user=user,
        ip=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )
    set_login_cookies(response, access_token=access_token, refresh_token=refresh_token)
    return TotpVerifyResponse(access_token=access_token)


@router.post("/totp-recover", response_model=TotpRecoverResponse)
def totp_recover(body: TotpRecoverRequest, db: DbSession, request: Request, response: Response) -> TotpRecoverResponse:
    """Recover login with recovery code and return access token + TOTP status."""
    token, totp_enabled = recover_totp(db, body.refresh_token, body.recovery_code)
    user_id = get_id_from_token(token)
    user = db.get(User, user_id) if user_id else None
    if user is None:
        raise AppError("USER_NOT_FOUND", "User not found.", 401)
    access_token, refresh_token = create_login_session_and_tokens(
        db,
        user=user,
        ip=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )
    set_login_cookies(response, access_token=access_token, refresh_token=refresh_token)
    return TotpRecoverResponse(access_token=access_token, totp_enabled=totp_enabled)


@router.post("/totp-disable")
def totp_disable(body: TotpDisableRequest, db: DbSession) -> None:
    """Disable TOTP protection using valid recovery code."""
    disable_totp(db, body.access_token, body.recovery_code)
