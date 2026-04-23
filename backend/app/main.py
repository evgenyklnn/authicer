import uuid
import json
import logging
from pathlib import Path
from logging.handlers import RotatingFileHandler
from time import perf_counter
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.v1.router import api_v1_router
from app.core.exceptions import AppError
from app.schemas.errors import ErrorBody, ErrorResponse

# API version prefix; routes with errors go through handlers below
API_PREFIX = "/api/v1"

app = FastAPI(title="Authicer API", version="0.2.0")
app.include_router(api_v1_router, prefix=API_PREFIX)
request_logger = logging.getLogger("authicer.request")

_LOG_DIR = Path(__file__).resolve().parent.parent / "logs"
_LOG_FILE = _LOG_DIR / "http.log"
_LOG_MAX_BYTES = 5 * 1024 * 1024  # 5 MB
_LOG_BACKUP_COUNT = 5


def _configure_request_logger() -> None:
    """Configure rotating file logging for structured HTTP request logs."""
    _LOG_DIR.mkdir(parents=True, exist_ok=True)
    request_logger.setLevel(logging.INFO)
    request_logger.propagate = False

    for handler in request_logger.handlers:
        if isinstance(handler, RotatingFileHandler) and Path(handler.baseFilename) == _LOG_FILE:
            return

    file_handler = RotatingFileHandler(
        filename=_LOG_FILE,
        maxBytes=_LOG_MAX_BYTES,
        backupCount=_LOG_BACKUP_COUNT,
        encoding="utf-8",
    )
    file_handler.setFormatter(logging.Formatter("%(message)s"))
    request_logger.addHandler(file_handler)


_configure_request_logger()


def _new_request_id() -> str:
    """Generate per-request UUID v7 (time-ordered), fallback to UUID v4."""
    if hasattr(uuid, "uuid7"):
        return str(uuid.uuid7())
    return str(uuid.uuid4())

# JSON error response: { "error": { "code", "message", "requestId" } }
def _error_json(status_code: int, code: str, message: str, request_id: str) -> JSONResponse:
    body = ErrorResponse(error=ErrorBody(code=code, message=message, request_id=request_id))
    return JSONResponse(status_code=status_code, content=body.model_dump(by_alias=True))


# Add requestId to logs/response; 
# Client can send X-Request-Id or get generated
@app.middleware("http")
async def add_request_id(request: Request, call_next: Any) -> Any:
    request_id = _new_request_id()
    request.state.request_id = request_id
    started = perf_counter()
    try:
        response = await call_next(request)
    except Exception as exc:
        duration_ms = round((perf_counter() - started) * 1000, 2)
        request_logger.exception(
            json.dumps(
                {
                    "event": "http_request",
                    "request_id": request_id,
                    "method": request.method,
                    "path": request.url.path,
                    "query": request.url.query,
                    "status_code": 500,
                    "duration_ms": duration_ms,
                    "client_ip": request.client.host if request.client else None,
                    "error_type": type(exc).__name__,
                },
                ensure_ascii=False,
                separators=(",", ":"),
            )
        )
        raise
    response.headers["X-Request-Id"] = request_id
    duration_ms = round((perf_counter() - started) * 1000, 2)
    request_logger.info(
        json.dumps(
            {
                "event": "http_request",
                "request_id": request_id,
                "method": request.method,
                "path": request.url.path,
                "query": request.url.query,
                "status_code": response.status_code,
                "duration_ms": duration_ms,
                "client_ip": request.client.host if request.client else None,
            },
            ensure_ascii=False,
            separators=(",", ":"),
        )
    )
    return response


# Application errors (409 conflict, 401 login, etc.) - code and text from AppError
@app.exception_handler(AppError)
async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
    request_id = getattr(request.state, "request_id", _new_request_id())
    return _error_json(exc.status_code, exc.code, exc.message, request_id)


# 404 Not Found, 403 and other HTTPException Starlette/FastAPI - same error + code HTTP_<status>
@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    request_id = getattr(request.state, "request_id", _new_request_id())
    code = f"HTTP_{exc.status_code}"
    detail = exc.detail if isinstance(exc.detail, str) else str(exc.detail)
    return _error_json(exc.status_code, code, detail, request_id)


# Pydantic validation errors - 400 and code VALIDATION_ERROR
@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    request_id = getattr(request.state, "request_id", _new_request_id())
    errs = exc.errors()
    if errs:
        loc = errs[0].get("loc", ())
        msg = errs[0].get("msg", "Validation error")
        message = f"{loc[-1]}: {msg}" if loc else msg
    else:
        message = "Validation error"
    return _error_json(400, "VALIDATION_ERROR", message, request_id)


# Service root; no error - no error wrapper
@app.get("/")
def root() -> dict[str, str]:
    return {"service": "authicer", "api": API_PREFIX}
