from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class SessionOut(BaseModel):
    id: UUID
    created_at: datetime
    expires_at: datetime
    revoked_at: datetime | None = None
    last_used_at: datetime | None = None
    ip: str | None = None
    user_agent: str | None = None
    device_id: UUID | None = None


class SessionsListResponse(BaseModel):
    status: str
    sessions: list[SessionOut]


class SessionRevokeResponse(BaseModel):
    status: str
    message: str

