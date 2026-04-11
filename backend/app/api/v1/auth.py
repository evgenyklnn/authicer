from fastapi import APIRouter

from app.api.deps import DbSession
from app.services.auth_service import login_user, register_user, register_totp, verify_totp_code
from app.schemas.auth import LoginRequest, LoginResponse, RegisterRequest, RegisterResponse, TotpSetupRequest, TotpSetupResponse, TotpVerifyRequest, TotpVerifyResponse

router = APIRouter()

# register user with email and password and return User model
@router.post("/register", response_model=RegisterResponse, status_code=201)
def register(body: RegisterRequest, db: DbSession) -> RegisterResponse:
    user = register_user(db, body)
    return RegisterResponse(id=user.id, email=user.email)

# login user with email and password and return JWT or raise AppError 401 with the same text (anti user-enumeration)
@router.post("/login", response_model=LoginResponse)
def login(body: LoginRequest, db: DbSession) -> LoginResponse:
    token, token_type = login_user(db, body)
    return LoginResponse(access_token=token, token_type=token_type)

# setup TOTP for existing user, return URL to add to authenticator app,
# or raise AppError if user not found or TOTP already setup or token is invalid or expired
@router.post("/totp-setup", response_model=TotpSetupResponse)
def totp_setup(body: TotpSetupRequest, db: DbSession) -> TotpSetupResponse:
    url, refresh_token = register_totp(db, body.access_token)
    return TotpSetupResponse(totp_url=url, refresh_token=refresh_token)

# verify TOTP code for existing user, return JWT if code is correct and TOTP is setup,
# or raise AppError if user not found or TOTP not setup or code is incorrect
@router.post("/totp-verify", response_model=TotpVerifyResponse)
def totp_verify(body: TotpVerifyRequest, db: DbSession) -> TotpVerifyResponse:
    token = verify_totp_code(db, body.refresh_token, body.code)
    return TotpVerifyResponse(access_token=token)
