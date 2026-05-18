import re
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field, field_validator

class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    ip_address: str
    # validate password
    @field_validator("password")
    @classmethod
    def password_strength(cls, v: str) -> str:
        if not re.search(r"[A-Za-zА-Яа-яёЁ]", v):
            raise ValueError("Password must contain at least one letter")
        if not re.search(r"\d", v):
            raise ValueError("Password must contain at least one digit")
        return v

# response for registered user
class RegisterResponse(BaseModel):
    id: UUID
    email: str

# request for login user with email and password
class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)
    ip_address: str 

# response for logged in user with access token and token type
class LoginResponse(BaseModel):
    access_token: str
    token_type: str # "refresh" if TOTP is set up, else "bearer"
    