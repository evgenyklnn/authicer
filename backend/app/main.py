import uuid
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


def _new_request_id() -> str:
    return str(uuid.uuid4())

# JSON error response: { "error": { "code", "message", "requestId" } }
def _error_json(status_code: int, code: str, message: str, request_id: str) -> JSONResponse:
    body = ErrorResponse(error=ErrorBody(code=code, message=message, request_id=request_id))
    return JSONResponse(status_code=status_code, content=body.model_dump(by_alias=True))


# Add requestId to logs/response; 
# Client can send X-Request-Id or get generated
@app.middleware("http")
async def add_request_id(request: Request, call_next: Any) -> Any:
    request_id = request.headers.get("x-request-id") or _new_request_id()
    request.state.request_id = request_id
    response = await call_next(request)
    response.headers["X-Request-Id"] = request_id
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
