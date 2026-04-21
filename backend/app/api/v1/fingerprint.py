from fastapi import APIRouter, Header

from app.api.deps import DbSession
from app.services.fingerprint_service import fingerprint_check_device_status, fingerprint_verify_sign, fingerprint_register_device, fingerprint_get_devices
from app.schemas.fingerprint import (
    FingerprintChallengeRequest, FingerprintChallengeResponse,
    FingerprintRegisterRequest, FingerprintRegisterResponse,
    FingerprintVerifyRequest, FingerprintVerifyResponse,
    FingerprintGetDevicesResponse
)

router = APIRouter()

@router.post("/device-challenge", response_model=FingerprintChallengeResponse)
def fingerprint_device_challenge(body: FingerprintChallengeRequest, db: DbSession) -> FingerprintChallengeResponse:
    status, device_id, token, challenge = fingerprint_check_device_status(db, body.fingerprint, body.app_id)
    return FingerprintChallengeResponse(status=status, device_id=device_id, token=token, challenge=challenge)

@router.post("/device-verify", response_model=FingerprintVerifyResponse)
def fingerprint_device_verify(body: FingerprintVerifyRequest, db: DbSession) -> FingerprintVerifyResponse:
    status, token = fingerprint_verify_sign(db, body.device_id, body.signature)
    return FingerprintVerifyResponse(status=status, token=token)

@router.post("/device-register", response_model=FingerprintRegisterResponse)
def fingerprint_device_register(body: FingerprintRegisterRequest, db: DbSession) -> FingerprintRegisterResponse:
    status, device_id, challenge = fingerprint_register_device(db, body.user_id, body.app_id, body.fingerprint, body.key_id)
    return FingerprintRegisterResponse(status=status, device_id=device_id, challenge=challenge)

@router.get("/devices", response_model=FingerprintGetDevicesResponse)
def fingerprint_device_register(db: DbSession, authorization: str = Header(...)) -> FingerprintGetDevicesResponse:
    status, devices = fingerprint_get_devices(db, authorization)
    return FingerprintGetDevicesResponse(status=status, devices=devices)