from fastapi import APIRouter, Request

from app.api.deps import DbSession
from app.schemas.auth import LoginRequest, LoginResponse, RegisterRequest, RegisterResponse
from app.services.auth_service import login_user, register_user

router = APIRouter()


def get_ip(request: Request) -> str:
    """Extract client IP from X-Forwarded-For or direct client socket."""
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        ip = forwarded.split(",")[0].strip()
    else:
        ip = request.client.host
    return ip


@router.post("/register", response_model=RegisterResponse, status_code=201)
def register(body: RegisterRequest, db: DbSession, request: Request) -> RegisterResponse:
    """Register user with email/password and return created user payload."""
    user = register_user(db, body, get_ip(request=request))
    return RegisterResponse(id=user.id, email=user.email)


@router.post("/login", response_model=LoginResponse)
def login(body: LoginRequest, db: DbSession, request: Request) -> LoginResponse:
    """Authenticate user and return access token + token type."""
    token, token_type = login_user(db, body, get_ip(request))
    return LoginResponse(access_token=token, token_type=token_type)
