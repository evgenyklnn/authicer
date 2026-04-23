from fastapi import APIRouter

from app.api.deps import DbSession
from app.schemas.totp import (
    TotpDisableRequest,
    TotpRecoverRequest, TotpRecoverResponse,
    TotpSetupRequest, TotpSetupResponse,
    TotpVerifyRequest, TotpVerifyResponse,
)
from app.services.totp_service import disable_totp, recover_totp, setup_totp, verify_totp_code

router = APIRouter()


@router.post("/totp-setup", response_model=TotpSetupResponse)
def totp_setup(body: TotpSetupRequest, db: DbSession) -> TotpSetupResponse:
    """Generate TOTP secret and recovery codes for authenticated user."""
    url, reserve_codes, refresh_token = setup_totp(db, body.access_token)
    return TotpSetupResponse(totp_url=url, refresh_token=refresh_token, reserve_codes=reserve_codes)


@router.post("/totp-verify", response_model=TotpVerifyResponse)
def totp_verify(body: TotpVerifyRequest, db: DbSession) -> TotpVerifyResponse:
    """Verify one-time code and exchange refresh-like token to access token."""
    token = verify_totp_code(db, body.refresh_token, body.code)
    return TotpVerifyResponse(access_token=token)


@router.post("/totp-recover", response_model=TotpRecoverResponse)
def totp_recover(body: TotpRecoverRequest, db: DbSession) -> TotpRecoverResponse:
    """Recover login with recovery code and return access token + TOTP status."""
    token, totp_enabled = recover_totp(db, body.refresh_token, body.recovery_code)
    return TotpRecoverResponse(access_token=token, totp_enabled=totp_enabled)


@router.post("/totp-disable")
def totp_disable(body: TotpDisableRequest, db: DbSession) -> None:
    """Disable TOTP protection using valid recovery code."""
    disable_totp(db, body.access_token, body.recovery_code)
