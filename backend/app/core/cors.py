"""CORS configuration for browser clients on external origins."""

from __future__ import annotations

import json
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings

logger = logging.getLogger(__name__)

CORS_ALLOW_HEADERS = [
    "Authorization",
    "Content-Type",
    "Accept",
    "X-Request-Id",
    "X-Api-Key",
    "X-Api-Key-Secret",
    "X-Api-Key-Id",
]

CORS_EXPOSE_HEADERS = ["X-Request-Id"]


def parse_cors_origins(raw: str) -> list[str]:
    """Parse comma- or whitespace-separated origin list (scheme + host + optional port)."""
    origins: list[str] = []
    for part in raw.replace("\n", ",").split(","):
        origin = part.strip().rstrip("/")
        if not origin:
            continue
        if origin not in origins:
            origins.append(origin)
    return origins


class StrictOriginMiddleware:
    """ASGI middleware: reject browser requests from non-whitelisted Origins with 403."""

    def __init__(self, app, allowed_origins: list[str]) -> None:
        self.app = app
        self.allowed: set[str] = {o.rstrip("/") for o in allowed_origins}

    async def __call__(self, scope, receive, send):
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return

        origin: str | None = None
        for name, value in scope.get("headers", []):
            if name == b"origin":
                origin = value.decode("latin-1").rstrip("/")
                break

        if origin and origin not in self.allowed:
            logger.warning("cors_origin_rejected origin=%s path=%s", origin, scope.get("path"))
            body = json.dumps(
                {
                    "error": {
                        "code": "CORS_ORIGIN_NOT_ALLOWED",
                        "message": "Origin is not allowed by CORS policy.",
                    }
                }
            ).encode("utf-8")
            await send(
                {
                    "type": "http.response.start",
                    "status": 403,
                    "headers": [
                        (b"content-type", b"application/json"),
                        (b"content-length", str(len(body)).encode("ascii")),
                        (b"vary", b"Origin"),
                    ],
                }
            )
            await send({"type": "http.response.body", "body": body})
            return

        await self.app(scope, receive, send)


def configure_cors(app: FastAPI) -> None:
    """Attach strict CORS stack when enabled and at least one origin is configured.

    Same-origin SPA (nginx proxies /api on the same host) does not need CORS at all,
    but enabling it with the production domain in the whitelist is safe and lets
    browsers send `Origin` on POST/PUT.
    """
    if not settings.cors_enabled:
        logger.info("cors_disabled")
        return

    origins = parse_cors_origins(settings.cors_allow_origins)
    if not origins:
        logger.warning("cors_enabled_but_no_origins: set CORS_ALLOW_ORIGINS")
        return

    # CORSMiddleware adds Access-Control-* for whitelisted Origins (preflight + actual).
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=settings.cors_allow_credentials,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=CORS_ALLOW_HEADERS,
        expose_headers=CORS_EXPOSE_HEADERS,
        max_age=600,
    )
    # Strict gate is added AFTER CORSMiddleware → ends up OUTERMOST in Starlette stack,
    # so 403 is returned before any Access-Control-Allow-Origin can leak for evil origins.
    app.add_middleware(StrictOriginMiddleware, allowed_origins=origins)

    logger.info(
        "cors_enabled origins=%s credentials=%s strict=true",
        origins,
        settings.cors_allow_credentials,
    )
