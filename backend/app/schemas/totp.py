from pydantic import BaseModel

class TotpSetupRequest(BaseModel):
    """Request for TOTP setup for existing user with access token"""
    access_token: str


class TotpSetupResponse(BaseModel):
    """Response for TOTP setup with URL to add to authenticator app"""
    totp_url: str
    refresh_token: str # token to make sure that user added TOTP to authenticator app
    token_type: str = "refresh"
    reserve_codes: list[str] # codes to use if user loses access to authenticator app


class TotpVerifyRequest(BaseModel):
    """
    Request for totp verification after password authentication
    with refresh token from login response and TOTP code from authenticator app
    """
    refresh_token: str # token from password login response
    code: str


class TotpVerifyResponse(BaseModel):
    """Response for TOTP verification with authorized access token"""
    access_token: str
    token_type: str = "bearer"


class TotpRecoverRequest(BaseModel):
    """Request for TOTP recovery with refresh token from login response and recovery code"""
    refresh_token: str # token from password login response
    recovery_code: str


class TotpRecoverResponse(BaseModel):
    """Response for TOTP recovery with authorized access token"""
    access_token: str
    token_type: str = "bearer"
    totp_enabled: bool
    

class TotpDisableRequest(BaseModel):
    """Request for TOTP disable with authorized access token"""
    access_token: str
    recovery_code: str
