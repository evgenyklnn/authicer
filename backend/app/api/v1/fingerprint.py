from uuid import UUID

from fastapi import APIRouter, Header, Request

from app.api.deps import DbSession
from app.schemas.fingerprint import (
    FingerprintChallengeRequest, FingerprintChallengeResponse,
    FingerprintDeviceDeleteResponse,
    FingerprintGetDevicesResponse,
    FingerprintVerifyRequest, FingerprintVerifyResponse,
    FingerprintRegisterRequest, FingerprintRegisterResponse,
)
from app.services.fingerprint_service import (
    fingerprint_check_device_status,
    fingerprint_get_devices,
    fingerprint_register_device,
    fingerprint_service_delete_device,
    fingerprint_verify_sign,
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


@router.post("/device-challenge", response_model=FingerprintChallengeResponse)
def fingerprint_device_challenge(body: FingerprintChallengeRequest, db: DbSession, request: Request) -> FingerprintChallengeResponse:
    """Start device challenge flow for provided fingerprint and email."""
    status, device_id, token, challenge = fingerprint_check_device_status(db, body.email, body.fingerprint, get_ip(request=request))
    return FingerprintChallengeResponse(status=status, device_id=device_id, token=token, challenge=challenge)


@router.post("/device-verify", response_model=FingerprintVerifyResponse)
def fingerprint_device_verify(body: FingerprintVerifyRequest, db: DbSession, request: Request) -> FingerprintVerifyResponse:
    """Verify signed challenge for device and return auth token."""
    status, token = fingerprint_verify_sign(db, body.device_id, body.signature, get_ip(request=request))
    return FingerprintVerifyResponse(status=status, token=token)


@router.post("/device-register", response_model=FingerprintRegisterResponse)
def fingerprint_device_register(body: FingerprintRegisterRequest, db: DbSession) -> FingerprintRegisterResponse:
    """Register a new trusted device and return challenge payload."""
    status, device_id, challenge = fingerprint_register_device(db, body.user_id, body.app_id, body.fingerprint, body.key_id)
    return FingerprintRegisterResponse(status=status, device_id=device_id, challenge=challenge)


@router.get("/devices", response_model=FingerprintGetDevicesResponse)
def fingerprint_device_list(db: DbSession, authorization: str = Header(...)) -> FingerprintGetDevicesResponse:
    """List trusted devices for current authenticated user."""
    status, devices = fingerprint_get_devices(db, authorization)
    return FingerprintGetDevicesResponse(status=status, devices=devices)


@router.delete("/devices/{devices_id}", response_model=FingerprintDeviceDeleteResponse)
def fingerprint_device_delete(db: DbSession, devices_id: UUID, authorization: str = Header(...)) -> FingerprintDeviceDeleteResponse:
    """Delete trusted device by id for current authenticated user."""
    status, msg = fingerprint_service_delete_device(db, devices_id, authorization)
    return FingerprintDeviceDeleteResponse(status=status, message=msg)
