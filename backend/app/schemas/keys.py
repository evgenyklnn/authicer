from pydantic import BaseModel
from datetime import datetime
from uuid import UUID

class ApiKeyOut(BaseModel):
    id: UUID
    name: str
    public_id: str
    secret_hint: str
    created_at: datetime
    last_used_at: datetime | None

class KeysGetResponse(BaseModel):
    status: str
    keys: list[ApiKeyOut]

class KeysCreateRequest(BaseModel):
    name: str

class KeysCreateResponse(BaseModel):
    status: str
    api_key: str

class KeysDeleteResponse(BaseModel):
    status: str
    message: str
