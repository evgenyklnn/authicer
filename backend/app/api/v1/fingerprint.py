from uuid import UUID

from fastapi import APIRouter, Header, Request, Response
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, DbSession, get_user_from_bearer_session
from app.api.device_auth import DeviceSpaOrUserAuth
from app.core.exceptions import AppError
from app.core.security import get_id_from_token
from app.models.user import User
from app.schemas.fingerprint import (
    FingerprintChallengeRequest,
    FingerprintChallengeResponse,
    FingerprintDeviceDeleteResponse,
    FingerprintGetDevicesResponse,
    FingerprintRegisterRequest,
    FingerprintRegisterResponse,
)
from app.services.fingerprint_service import (
    assert_device_api_access,
    fingerprint_check_device_status,
    fingerprint_get_devices,
    fingerprint_register_device,
    fingerprint_service_delete_device,
)
from app.services.session_service import create_login_session_and_tokens, set_login_cookies

router = APIRouter()


def _session_from_provisional_token(db: Session, request: Request, response: Response, token: str, ip: str) -> str:
    user_id = get_id_from_token(token)
    user = db.get(User, user_id) if user_id else None
    if user is None:
        raise AppError("USER_NOT_FOUND", "User not found.", 401)
    access_token, refresh_token = create_login_session_and_tokens(
        db,
        user=user,
        ip=ip,
        user_agent=request.headers.get("user-agent"),
    )
    set_login_cookies(response, access_token=access_token, refresh_token=refresh_token)
    return access_token


@router.post("/device-challenge", response_model=FingerprintChallengeResponse)
def fingerprint_device_challenge(
    body: FingerprintChallengeRequest,
    db: DbSession,
    request: Request,
    response: Response,
    client: DeviceSpaOrUserAuth,
) -> FingerprintChallengeResponse:
    """Device login with fingerprint/email, authenticated by X-Api-Key."""
    status, id, token = fingerprint_check_device_status(
        db,
        body.email,
        body.fingerprint,
        body.ip_address,
        client,
    )
    if status == "200" and token and client.kind != "user":
        token = _session_from_provisional_token(db, request, response, token, body.ip_address)
    return FingerprintChallengeResponse(status=status, device_id=id, token=token, challenge=None)

@router.post("/device-register", response_model=FingerprintRegisterResponse)
def fingerprint_device_register(
    body: FingerprintRegisterRequest,
    db: DbSession,
    client: DeviceSpaOrUserAuth,
    authorization: str | None = Header(default=None),
) -> FingerprintRegisterResponse:
    """
    Register trusted device. SPA client key requires Bearer matching user_id.
    User composite key may be used without Bearer.
    """
    try:
        user_uuid = UUID(body.user_id)
        key_uuid = UUID(body.key_id)
    except ValueError:
        raise AppError("INVALID_ID", "Invalid user_id or key_id format.", 400)

    if client.kind == "spa":
        if not authorization or not authorization.startswith("Bearer "):
            raise AppError("UNAUTHORIZED", "Bearer token required when using SPA client API key.", 401)
        sess_user = get_user_from_bearer_session(db, authorization)
        if sess_user.id != user_uuid:
            raise AppError("FORBIDDEN", "user_id must match the authenticated session.", 403)

    status, device_id = fingerprint_register_device(
        db,
        user_uuid,
        body.app_id,
        body.fingerprint,
        key_uuid,
        client,
    )
    return FingerprintRegisterResponse(status=status, device_id=UUID(device_id), challenge=None)


@router.get("/devices", response_model=FingerprintGetDevicesResponse)
def fingerprint_device_list(
    db: DbSession,
    user: CurrentUser,
    client: DeviceSpaOrUserAuth,
) -> FingerprintGetDevicesResponse:
    assert_device_api_access(user, client)
    status, devices = fingerprint_get_devices(db, user)
    return FingerprintGetDevicesResponse(status=status, devices=devices)


@router.delete("/devices/{devices_id}", response_model=FingerprintDeviceDeleteResponse)
def fingerprint_device_delete(
    db: DbSession,
    devices_id: UUID,
    user: CurrentUser,
    client: DeviceSpaOrUserAuth,
) -> FingerprintDeviceDeleteResponse:
    assert_device_api_access(user, client)
    status, msg = fingerprint_service_delete_device(db, devices_id, user)
    return FingerprintDeviceDeleteResponse(status=status, message=msg)
