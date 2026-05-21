"""CORS configuration for browser clients on external origins."""

from __future__ import annotations

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings

logger = logging.getLogger(__name__)

# Headers used by Authicer API (Bearer, cookies, public device integration).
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


def configure_cors(app: FastAPI) -> None:
    """
    Attach CORSMiddleware when enabled and at least one origin is configured.

    Same-origin SPA (nginx proxies /api) does not need CORS.
    Enable for third-party sites calling /api/v1/public/* from browser JavaScript.
    """
    if not settings.cors_enabled:
        logger.info("cors_disabled")
        return

    origins = parse_cors_origins(settings.cors_allow_origins)
    if not origins:
        logger.warning("cors_enabled_but_no_origins: set CORS_ALLOW_ORIGINS")
        return

    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=settings.cors_allow_credentials,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=CORS_ALLOW_HEADERS,
        expose_headers=CORS_EXPOSE_HEADERS,
        max_age=600,
    )
    logger.info("cors_enabled origins=%s credentials=%s", origins, settings.cors_allow_credentials)
