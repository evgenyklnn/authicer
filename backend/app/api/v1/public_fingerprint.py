from fastapi import APIRouter, Request, Response

from app.api.deps import ApiKeyAuth, DbSession
from app.core.exceptions import AppError
from app.core.security import get_id_from_token
from app.models.user import User
from app.schemas.fingerprint import (
    FingerprintChallengeRequest,
    FingerprintChallengeResponse,
    FingerprintRegisterRequest,
    FingerprintRegisterResponse,
    FingerprintVerifyRequest,
    FingerprintVerifyResponse,
)
from app.services.fingerprint_service import (
    fingerprint_check_device_status,
    fingerprint_register_device,
    fingerprint_verify_sign,
)
from app.services.session_service import create_login_session_and_tokens, set_login_cookies

router = APIRouter()


def get_ip(request: Request) -> str:
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


@router.post("/device-challenge", response_model=FingerprintChallengeResponse)
def public_device_challenge(
    body: FingerprintChallengeRequest,
    db: DbSession,
    request: Request,
    response: Response,
    api_key: ApiKeyAuth,
) -> FingerprintChallengeResponse:
    """
    Start external device challenge flow.
    Requires X-Api-Key-Id + X-Api-Key-Secret headers.
    """
    status, device_id, token, challenge = fingerprint_check_device_status(
        db,
        body.email,
        body.fingerprint,
        get_ip(request=request),
        api_key_id=api_key.id,
    )
    if status == "200" and token:
        user_id = get_id_from_token(token)
        user = db.get(User, user_id) if user_id else None
        if user is None:
            raise AppError("USER_NOT_FOUND", "User not found.", 401)
        access_token, refresh_token = create_login_session_and_tokens(
            db,
            user=user,
            ip=get_ip(request),
            user_agent=request.headers.get("user-agent"),
        )
        set_login_cookies(response, access_token=access_token, refresh_token=refresh_token)
        token = access_token
    return FingerprintChallengeResponse(status=status, device_id=device_id, token=token, challenge=challenge)


@router.post("/device-verify", response_model=FingerprintVerifyResponse)
def public_device_verify(
    body: FingerprintVerifyRequest,
    db: DbSession,
    request: Request,
    response: Response,
    api_key: ApiKeyAuth,
) -> FingerprintVerifyResponse:
    """
    Verify external signed challenge for device.
    Requires X-Api-Key-Id + X-Api-Key-Secret headers.
    """
    status, token = fingerprint_verify_sign(
        db,
        body.device_id,
        body.signature,
        get_ip(request=request),
        api_key_id=api_key.id,
    )
    if status == "200":
        user_id = get_id_from_token(token)
        user = db.get(User, user_id) if user_id else None
        if user is None:
            raise AppError("USER_NOT_FOUND", "User not found.", 401)
        access_token, refresh_token = create_login_session_and_tokens(
            db,
            user=user,
            ip=get_ip(request),
            user_agent=request.headers.get("user-agent"),
        )
        set_login_cookies(response, access_token=access_token, refresh_token=refresh_token)
        token = access_token
    return FingerprintVerifyResponse(status=status, token=token)


@router.post("/device-register", response_model=FingerprintRegisterResponse)
def public_device_register(
    body: FingerprintRegisterRequest,
    db: DbSession,
    api_key: ApiKeyAuth,
) -> FingerprintRegisterResponse:
    """
    Register external trusted device.
    Requires X-Api-Key-Id + X-Api-Key-Secret headers.
    """
    if body.key_id is not None and body.key_id != str(api_key.id):
        raise AppError("KEY_MISMATCH", "Request key_id does not match API key header.", 400)

    status, device_id, challenge = fingerprint_register_device(
        db,
        body.user_id,
        body.app_id,
        body.fingerprint,
        body.key_id or str(api_key.id),
    )
    return FingerprintRegisterResponse(status=status, device_id=device_id, challenge=challenge)
