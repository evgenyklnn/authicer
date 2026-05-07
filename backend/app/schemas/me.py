import re
from uuid import UUID
from datetime import datetime

from pydantic import BaseModel, Field, field_validator


class MeResponse(BaseModel):
    id: UUID
    email: str
    role: str
    is_active: bool
    two_factor_enabled: bool
    avatar_url: str | None


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(..., min_length=1, max_length=128)
    new_password: str = Field(..., min_length=8, max_length=128)

    @field_validator("new_password")
    @classmethod
    def password_strength(cls, v: str) -> str:
        if not re.search(r"[A-Za-zА-Яа-яёЁ]", v):
            raise ValueError("Password must contain at least one letter")
        if not re.search(r"\d", v):
            raise ValueError("Password must contain at least one digit")
        return v


class DocumentOut(BaseModel):
    id: str
    name: str
    size_bytes: int
    created_at: datetime


class DocumentsListResponse(BaseModel):
    status: str
    documents: list[DocumentOut]
