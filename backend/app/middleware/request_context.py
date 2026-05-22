from time import perf_counter
from typing import Any

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.types import ASGIApp

from app.core.http.errors import error_json
from app.core.http.logging import get_request_logger, log_http_request
from app.core.http.rate_limit import check_rate_limit
from app.core.http.request_id import new_request_id


class RequestContextMiddleware(BaseHTTPMiddleware):
    """Attach request id, enforce rate-limit and emit structured request logs."""

    def __init__(self, app: ASGIApp) -> None:
        super().__init__(app)
        self.logger = get_request_logger()

    async def dispatch(self, request: Request, call_next: Any) -> Any:
        try:
            request_id = request.headers["X-Request-Id"]
        except KeyError:
            request_id = new_request_id()
        request.state.request_id = request_id
        started = perf_counter()

        limited = await check_rate_limit(request, request_id)
        if limited:
            response = error_json(
                429,
                "RATE_LIMIT_EXCEEDED",
                "Too many requests. Please retry later.",
                request_id,
            )
            response.headers["X-Request-Id"] = request_id
            response.headers["Retry-After"] = str(limited["retry_after"])
            duration_ms = round((perf_counter() - started) * 1000, 2)
            log_http_request(
                request,
                request_id,
                429,
                duration_ms,
                extra={
                    "rate_limit_rule": limited["rule_name"],
                    "rate_limit_retry_after": limited["retry_after"],
                },
            )
            return response

        try:
            response = await call_next(request)
            response.headers["X-Request-Id"] = request_id
            duration_ms = round((perf_counter() - started) * 1000, 2)
            log_http_request(request, request_id, response.status_code, duration_ms)
            return response
        except Exception as exc:
            duration_ms = round((perf_counter() - started) * 1000, 2)
            log_http_request(request, request_id, 500, duration_ms, error_type=type(exc).__name__)
            self.logger.exception("Unhandled exception during request processing")
            raise
