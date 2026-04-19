from fastapi import APIRouter

from app.api.deps import DbSession
from app.services.totp_service import (
    setup_totp,
    verify_totp_code,
    recover_totp,
    disable_totp
)
from app.schemas.totp import (
    TotpSetupRequest, TotpSetupResponse, 
    TotpVerifyRequest, TotpVerifyResponse, 
    TotpRecoverRequest, TotpRecoverResponse,
    TotpDisableRequest
)

router = APIRouter()

@router.post("/totp-setup", response_model=TotpSetupResponse)
def totp_setup(body: TotpSetupRequest, db: DbSession) -> TotpSetupResponse:
    """
    Setup TOTP for existing user, return URL to add to authenticator app,
    raise AppError if user not found or TOTP already setup or token is invalid or expired
    """
    url, reserve_codes, refresh_token = setup_totp(db, body.access_token)
    return TotpSetupResponse(totp_url=url, refresh_token=refresh_token, reserve_codes=reserve_codes)

@router.post("/totp-verify", response_model=TotpVerifyResponse)
def totp_verify(body: TotpVerifyRequest, db: DbSession) -> TotpVerifyResponse:
    """
    Verify TOTP code for existing user, return JWT,
    raise AppError if user not found or TOTP not setup or code is incorrect
    """
    token = verify_totp_code(db, body.refresh_token, body.code)
    return TotpVerifyResponse(access_token=token)

@router.post("/totp-recover", response_model=TotpRecoverResponse)
def totp_recover(body: TotpRecoverRequest, db: DbSession) -> TotpRecoverResponse:
    """
    Recover TOTP for existing user using recovery code, return access token and TOTP enabled status,
    raise AppError if user not found or TOTP not setup or code is incorrect
    """
    token, totp_enabled = recover_totp(db, body.refresh_token, body.recovery_code)
    return TotpRecoverResponse(access_token=token, totp_enabled=totp_enabled)

@router.post("/totp-disable")
def totp_disable(body: TotpDisableRequest, db: DbSession) -> None:
    """
    Disable TOTP for existing user using recovery code ,
    raise AppError if user not found or TOTP not setup or code is incorrect
    """
    disable_totp(db, body.access_token, body.recovery_code)
