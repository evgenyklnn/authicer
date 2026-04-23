from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models.user import UserRole


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: str
    ip_address: str | None
    role: UserRole
    created_at: datetime
    is_active: bool
    two_factor_enabled: bool


class AdminUserBanRequest(BaseModel):
    ban_reason: str
    message: str = ""
    time_ban: int = Field(default=0, ge=0)


class AdminUserBanResponse(BaseModel):
    status: str
    message: str


class AdminUserGetResponse(BaseModel):
    users: list[UserOut]
