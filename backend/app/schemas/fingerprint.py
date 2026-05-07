from pydantic import BaseModel
from uuid import UUID
from datetime import datetime
from typing import Optional
from enum import Enum

class DeviceStatus(str, Enum):
    PENDING = "PENDING"
    ACTIVE = "ACTIVE"

class DeviceOut(BaseModel):
    id: UUID
    user_id: UUID
    api_key_id: UUID
    fingerprint_hash: str
    status: DeviceStatus
    pending_expires_at: Optional[datetime] = None
    created_at: datetime
    last_used: Optional[datetime] = None

class FingerprintRegisterRequest(BaseModel):
    user_id: str
    app_id: str
    fingerprint: str
    key_id: Optional[str] = None  # optional for public API (secret-only auth)

class FingerprintRegisterResponse(BaseModel):
    status: str 
    device_id: Optional[UUID] = None
    challenge: Optional[str] = None

class FingerprintChallengeRequest(BaseModel):
    app_id: str
    email: str
    fingerprint: str

class FingerprintChallengeResponse(BaseModel):
    status: str
    device_id: Optional[str] = None
    token: Optional[str] = None
    challenge: Optional[str] = None

class FingerprintVerifyRequest(BaseModel):
    device_id: str
    signature: str
    key_id: Optional[str] = None

class FingerprintVerifyResponse(BaseModel):
    status: str
    token: Optional[str] = None

class FingerprintGetDevicesResponse(BaseModel):
    status: str
    devices: list[DeviceOut]

class FingerprintDeviceDeleteResponse(BaseModel):
    status: str
    message: str    
