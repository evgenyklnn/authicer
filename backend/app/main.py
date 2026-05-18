from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import HTMLResponse, JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.v1.router import api_v1_router
from app.core.http.errors import error_json
from app.core.http.rate_limit import close_rate_limit_client
from app.core.http.request_id import new_request_id
from app.core.exceptions import AppError
from app.db.session import SessionLocal
from app.middleware.request_context import RequestContextMiddleware
from app.services.seed_service import seed_admin, seed_api_key

# API version prefix; routes with errors go through handlers below
API_PREFIX = "/api/v1"

OPENAPI_TAGS = [
    {"name": "auth", "description": "Registration, login, refresh, logout"},
    {"name": "oauth", "description": "OAuth providers and callbacks"},
    {"name": "totp", "description": "Two-factor authentication with TOTP"},
    {"name": "fingerprint", "description": "Device fingerprint registration and verification"},
    {"name": "public-fingerprint", "description": "Public-facing fingerprint API for app integrations"},
    {"name": "me", "description": "Current user profile and account settings"},
    {"name": "keys", "description": "User API keys for signature-based auth"},
    {"name": "admin", "description": "Administrative user management endpoints"},
]

app = FastAPI(
    title="Authicer API",
    version="0.2.0",
    description=(
        "Authicer external HTTP API.\n\n"
        "Authentication methods:\n"
        "- Bearer access token (`Authorization: Bearer <token>`)\n"
        "- Cookie session (`authicer_access`, `authicer_refresh`) for browser flows\n"
        "- Tenant headers for public integrations (`X-Tenant-Id` / `X-Tenant-Slug`, `X-Api-Key`)\n\n"
        "Error format is unified as `{ error: { code, message, requestId } }`."
    ),
    docs_url=None,
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    openapi_tags=OPENAPI_TAGS,
    swagger_ui_parameters={
        "persistAuthorization": True,
        "displayRequestDuration": True,
        "docExpansion": "list",
    },
)
app.include_router(api_v1_router, prefix=API_PREFIX)
app.add_middleware(RequestContextMiddleware)


@app.get("/docs", include_in_schema=False)
def custom_swagger_ui() -> HTMLResponse:
    """Serve Swagger UI using unpkg CDN (fallback when jsdelivr is blocked)."""
    return get_swagger_ui_html(
        openapi_url=app.openapi_url,
        title=f"{app.title} - Swagger UI",
        swagger_js_url="https://unpkg.com/swagger-ui-dist@5/swagger-ui-bundle.js",
        swagger_css_url="https://unpkg.com/swagger-ui-dist@5/swagger-ui.css",
        swagger_favicon_url="https://fastapi.tiangolo.com/img/favicon.png",
        swagger_ui_parameters={
            "persistAuthorization": True,
            "displayRequestDuration": True,
            "docExpansion": "list",
        },
    )


@app.on_event("startup")
def run_startup_seed() -> None:
    """Seed bootstrap data like the first admin account."""
    db = SessionLocal()
    try:
        seed_admin(db)
        seed_api_key(db)
    finally:
        db.close()


@app.on_event("shutdown")
async def close_redis_client() -> None:
    """Close shared Redis client gracefully on app shutdown."""
    await close_rate_limit_client()


# Application errors (409 conflict, 401 login, etc.) - code and text from AppError
@app.exception_handler(AppError)
async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
    request_id = getattr(request.state, "request_id", new_request_id())
    return error_json(exc.status_code, exc.code, exc.message, request_id)


# 404 Not Found, 403 and other HTTPException Starlette/FastAPI - same error + code HTTP_<status>
@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    request_id = getattr(request.state, "request_id", new_request_id())
    if exc.status_code == 413:
        return error_json(413, "PAYLOAD_TOO_LARGE", "Uploaded file is too large.", request_id)
    if exc.status_code == 415:
        return error_json(415, "UNSUPPORTED_MEDIA_TYPE", "Unsupported file type.", request_id)
    code = f"HTTP_{exc.status_code}"
    detail = exc.detail if isinstance(exc.detail, str) else str(exc.detail)
    return error_json(exc.status_code, code, detail, request_id)


# Pydantic validation errors - 400 and code VALIDATION_ERROR
@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    request_id = getattr(request.state, "request_id", new_request_id())
    errs = exc.errors()
    if errs:
        loc = errs[0].get("loc", ())
        msg = errs[0].get("msg", "Validation error")
        message = f"{loc[-1]}: {msg}" if loc else msg
    else:
        message = "Validation error"
    return error_json(400, "VALIDATION_ERROR", message, request_id)


# Service root; no error - no error wrapper
@app.get("/")
def root() -> dict[str, str]:
    return {"service": "authicer", "api": API_PREFIX}
