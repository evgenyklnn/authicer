import json
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Any

from fastapi import Request

_LOG_DIR = Path(__file__).resolve().parents[3] / "logs"
_LOG_FILE = _LOG_DIR / "http.log"
_LOG_MAX_BYTES = 5 * 1024 * 1024  # 5 MB
_LOG_BACKUP_COUNT = 5
_LOGGER_NAME = "authicer.request"


def get_client_ip(request: Request) -> str:
    """Get client IP from X-Forwarded-For or connection info."""
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    if request.client:
        return request.client.host
    return "unknown"


def get_request_logger() -> logging.Logger:
    """Return configured request logger with rotating file handler."""
    logger = logging.getLogger(_LOGGER_NAME)
    _LOG_DIR.mkdir(parents=True, exist_ok=True)
    logger.setLevel(logging.INFO)
    logger.propagate = False

    for handler in logger.handlers:
        if isinstance(handler, RotatingFileHandler) and Path(handler.baseFilename) == _LOG_FILE:
            return logger

    file_handler = RotatingFileHandler(
        filename=_LOG_FILE,
        maxBytes=_LOG_MAX_BYTES,
        backupCount=_LOG_BACKUP_COUNT,
        encoding="utf-8",
    )
    file_handler.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(file_handler)
    return logger


def log_http_request(
    request: Request,
    request_id: str,
    status_code: int,
    duration_ms: float,
    *,
    error_type: str | None = None,
    extra: dict[str, Any] | None = None,
) -> None:
    """Write structured JSON log line for every request."""
    logger = get_request_logger()
    payload: dict[str, Any] = {
        "event": "http_request",
        "request_id": request_id,
        "method": request.method,
        "path": request.url.path,
        "query": request.url.query,
        "status_code": status_code,
        "duration_ms": duration_ms,
        "client_ip": get_client_ip(request),
    }
    if error_type:
        payload["error_type"] = error_type
    if extra:
        payload.update(extra)
    logger.info(json.dumps(payload, ensure_ascii=False, separators=(",", ":")))


def log_rate_limit_redis_error(request: Request, request_id: str, error_type: str) -> None:
    """Write structured warning when Redis is unavailable for rate limiting."""
    logger = get_request_logger()
    payload = {
        "event": "rate_limit_redis_error",
        "request_id": request_id,
        "method": request.method,
        "path": request.url.path,
        "error_type": error_type,
    }
    logger.warning(json.dumps(payload, ensure_ascii=False, separators=(",", ":")))
