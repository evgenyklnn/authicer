import re
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field, field_validator


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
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


# response for logged in user with access token and token type
class LoginResponse(BaseModel):
    access_token: str
    token_type: str # "refresh" if TOTP is set up, else "bearer"


# request for TOTP setup for existing user with access token
class TotpSetupRequest(BaseModel):
    access_token: str


# response for TOTP setup with URL to add to authenticator app
class TotpSetupResponse(BaseModel):
    totp_url: str
    refresh_token: str # token to make sure that user added TOTP to authenticator app
    token_type: str = "refresh"


# request for totp verification after password authentication
# with refresh token from login response and TOTP code from authenticator app
class TotpVerifyRequest(BaseModel):
    refresh_token: str # token from login response
    code: str


class TotpVerifyResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
