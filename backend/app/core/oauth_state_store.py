"""Short-lived OAuth state for providers with tight `state` length limits (e.g. Telegram)."""

from __future__ import annotations

import json
import secrets

from redis import Redis
from redis.exceptions import RedisError

from app.core.config import settings
from app.core.exceptions import AppError

_KEY_PREFIX = "oauth:state:"
_redis: Redis | None = None


def _client() -> Redis:
    global _redis
    if _redis is None:
        _redis = Redis.from_url(settings.redis_url, decode_responses=True)
    return _redis


def issue_short_oauth_state(provider: str, *, code_verifier: str) -> str:
    """Return a short random state and store PKCE verifier in Redis."""
    state = secrets.token_urlsafe(16)
    ttl = max(60, settings.oauth_state_expire_minutes * 60)
    payload = json.dumps({"provider": provider, "cv": code_verifier})
    try:
        _client().setex(f"{_KEY_PREFIX}{state}", ttl, payload)
    except RedisError as e:
        raise AppError(
            "SERVER_ERROR",
            "OAuth state storage is unavailable.",
            503,
        ) from e
    return state


def consume_short_oauth_state(state: str) -> tuple[str, str] | None:
    """Load and delete short OAuth state; return None if not found."""
    if not state or "." in state:
        return None
    key = f"{_KEY_PREFIX}{state}"
    try:
        raw = _client().get(key)
        if raw is None:
            return None
        _client().delete(key)
    except RedisError as e:
        raise AppError(
            "SERVER_ERROR",
            "OAuth state storage is unavailable.",
            503,
        ) from e
    data = json.loads(raw)
    provider = data.get("provider")
    verifier = data.get("cv")
    if not isinstance(provider, str) or not isinstance(verifier, str) or not verifier:
        return None
    return provider, verifier
