import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.v1.router import api_v1_router
from app.core.cors import configure_cors
from app.core.http.errors import error_json
from app.core.http.rate_limit import close_rate_limit_client
from app.core.http.request_id import new_request_id
from app.core.exceptions import AppError
from app.db.session import SessionLocal
from app.middleware.request_context import RequestContextMiddleware
from app.services.seed_service import seed_admin, seed_api_key

API_PREFIX = "/api/v1"
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Authicer API",
    version="0.2.0",
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
)
app.include_router(api_v1_router, prefix=API_PREFIX)
app.add_middleware(RequestContextMiddleware)
# Outermost: handles OPTIONS preflight before rate-limit / routing.
configure_cors(app)


@app.on_event("startup")
def run_startup_seed() -> None:
    """Seed bootstrap data (non-fatal: API starts even if seed fails)."""
    try:
        db = SessionLocal()
        try:
            seed_admin(db)
            seed_api_key(db)
        finally:
            db.close()
    except Exception:
        logger.exception("startup seed failed; API will still start")


@app.on_event("shutdown")
async def close_redis_client() -> None:
    """Close shared Redis client gracefully on app shutdown."""
    await close_rate_limit_client()


@app.exception_handler(AppError)
async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
    request_id = getattr(request.state, "request_id", new_request_id())
    return error_json(exc.status_code, exc.code, exc.message, request_id)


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


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    request_id = getattr(request.state, "request_id", new_request_id())
    return error_json(500, "SERVER_ERROR", "Internal server error.", request_id)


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


@app.get("/")
def root() -> dict[str, str]:
    return {"service": "authicer", "api": API_PREFIX, "openapi": "docs/api/swagger.yaml"}
