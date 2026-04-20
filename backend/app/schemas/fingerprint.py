from pydantic import BaseModel
from typing import Optional

from uuid import UUID

class FingerprintRegisterRequest(BaseModel):
    user_id: str
    app_id: str
    fingerprint: str
    key_id: str # id_key

class FingerprintRegisterResponse(BaseModel):
    status: str 
    device_id: Optional[UUID] = None
    challenge: Optional[str] = None

class FingerprintChallengeRequest(BaseModel):
    app_id: str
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