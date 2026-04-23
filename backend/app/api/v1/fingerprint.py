from fastapi import APIRouter, Header, Request
from uuid import UUID
from app.api.deps import DbSession
from app.services.fingerprint_service import fingerprint_check_device_status, fingerprint_verify_sign, fingerprint_register_device, fingerprint_get_devices, fingerprint_service_delete_device
from app.schemas.fingerprint import (
    FingerprintChallengeRequest, FingerprintChallengeResponse,
    FingerprintRegisterRequest, FingerprintRegisterResponse,
    FingerprintVerifyRequest, FingerprintVerifyResponse,
    FingerprintGetDevicesResponse,
    FingerprintDeviceDeleteResponse
)

router = APIRouter()

def get_ip(request: Request) -> str:
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        ip = forwarded.split(",")[0].strip()
    else:
        ip = request.client.host
    return ip


@router.post("/device-challenge", response_model=FingerprintChallengeResponse)
def fingerprint_device_challenge(body: FingerprintChallengeRequest, db: DbSession, request: Request) -> FingerprintChallengeResponse:
    status, device_id, token, challenge = fingerprint_check_device_status(db, body.email, body.fingerprint, get_ip(request=request))
    return FingerprintChallengeResponse(status=status, device_id=device_id, token=token, challenge=challenge)

@router.post("/device-verify", response_model=FingerprintVerifyResponse)
def fingerprint_device_verify(body: FingerprintVerifyRequest, db: DbSession, request: Request) -> FingerprintVerifyResponse:
    status, token = fingerprint_verify_sign(db, body.device_id, body.signature, get_ip(request=request))
    return FingerprintVerifyResponse(status=status, token=token)

@router.post("/device-register", response_model=FingerprintRegisterResponse)
def fingerprint_device_register(body: FingerprintRegisterRequest, db: DbSession) -> FingerprintRegisterResponse:
    status, device_id, challenge = fingerprint_register_device(db, body.user_id, body.app_id, body.fingerprint, body.key_id)
    return FingerprintRegisterResponse(status=status, device_id=device_id, challenge=challenge)

@router.get("/devices", response_model=FingerprintGetDevicesResponse)
def fingerprint_device_register(db: DbSession, authorization: str = Header(...)) -> FingerprintGetDevicesResponse:
    status, devices = fingerprint_get_devices(db, authorization)
    return FingerprintGetDevicesResponse(status=status, devices=devices)

@router.delete("/devices/{devices_id}", response_model=FingerprintDeviceDeleteResponse)
def fingerprint_device_delete(db: DbSession, devices_id: UUID, authorization: str = Header(...)) -> FingerprintDeviceDeleteResponse:
    status, msg = fingerprint_service_delete_device(db, devices_id, authorization)
    return FingerprintDeviceDeleteResponse(status=status, message=msg)
