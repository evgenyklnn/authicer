from pydantic import BaseModel

# request for TOTP setup for existing user with access token
class TotpSetupRequest(BaseModel):
    access_token: str


# response for TOTP setup with URL to add to authenticator app
class TotpSetupResponse(BaseModel):
    totp_url: str
    refresh_token: str # token to make sure that user added TOTP to authenticator app
    token_type: str = "refresh"
    reserve_codes: list[str] # codes to use if user loses access to authenticator app


# request for totp verification after password authentication
# with refresh token from login response and TOTP code from authenticator app
class TotpVerifyRequest(BaseModel):
    refresh_token: str # token from password login response
    code: str


# response for TOTP verification with authorized access token
class TotpVerifyResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


# request for totp recovery with refresh token from login response and recovery code
class TotpRecoverRequest(BaseModel):
    refresh_token: str # token from password login response
    recovery_code: str


# response for TOTP recovery with authorized access token
class TotpRecoverResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    totp_enabled: bool
