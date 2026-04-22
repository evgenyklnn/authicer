from fastapi import APIRouter, FastAPI, Request

from app.api.deps import DbSession
from app.services.auth_service import login_user, register_user
from app.schemas.auth import LoginRequest, LoginResponse, RegisterRequest, RegisterResponse

router = APIRouter()

def get_ip(request: Request) -> str:
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        ip = forwarded.split(",")[0].strip()
    else:
        ip = request.client.host
    return ip

# register user with email and password and return User model
@router.post("/register", response_model=RegisterResponse, status_code=201)
def register(body: RegisterRequest, db: DbSession, request: Request) -> RegisterResponse:
    user = register_user(db, body, get_ip(request=request))
    return RegisterResponse(id=user.id, email=user.email)

# login user with email and password and return JWT or raise AppError 401 with the same text (anti user-enumeration)
@router.post("/login", response_model=LoginResponse)
def login(body: LoginRequest, db: DbSession, request: Request) -> LoginResponse:
    token, token_type = login_user(db, body, get_ip(request))
    return LoginResponse(access_token=token, token_type=token_type)
