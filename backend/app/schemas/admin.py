from datetime import datetime
from uuid import UUID
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field
from app.models.user import UserRole

class AdminApiKeyOut(BaseModel):
    id: str
    name: str
    key: str
    created_at: str
    last_used_at: Optional[str]
    is_active: bool
    email: str

class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: str
    role: UserRole
    created_at: datetime
    last_login_at: datetime | None
    is_active: bool
    two_factor_enabled: bool
    has_active_session: bool
    active_sessions_count: int


class AdminUserBanRequest(BaseModel):
    ban_reason: str
    message: str = ""
    time_ban: int = Field(default=0, ge=0)


class AdminUserBanResponse(BaseModel):
    status: str
    message: str


class AdminUserDeleteResponse(BaseModel):
    status: str
    message: str


class AdminIpLocationOut(BaseModel):
    id: UUID
    user_id: UUID
    email: str
    role: UserRole
    is_active: bool
    last_login_at: datetime | None
    ip: str
    country: str | None
    latitude: float | None
    longitude: float | None


class AdminUserGetResponse(BaseModel):
    users: list[UserOut]


class AdminUserSessionsRevokeResponse(BaseModel):
    status: str
    message: str
    revoked_sessions_count: int


class AdminIpLocationsResponse(BaseModel):
    locations: list[AdminIpLocationOut]


class AdminIncidentOut(BaseModel):
    id: UUID
    user_id: UUID
    email: str
    incident_type: str
    weight: int
    timestamp: datetime
    notification_type: str
    message: str
    details: dict | str | None


class AdminIncidentsResponse(BaseModel):
    incidents: list[AdminIncidentOut]

class AdminApiKeysResponse(BaseModel):
    api_keys: list[AdminApiKeyOut]

class AdminApiKeyDeleteResponse(BaseModel):
    status: str
    message: str