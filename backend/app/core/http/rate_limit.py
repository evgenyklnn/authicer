import asyncio
from time import time
from typing import Any, NamedTuple

from fastapi import Request
from redis.asyncio import Redis, from_url
from redis.exceptions import RedisError

from app.core.config import settings
from app.core.http.logging import get_client_ip, log_rate_limit_redis_error

API_PREFIX = "/api/v1"
_redis_client: Redis | None = None


class RateLimitRule(NamedTuple):
    name: str
    limit: int
    window_seconds: int


def rule_for_request(method: str, path: str) -> RateLimitRule | None:
    """Choose rate-limit rule by method/path group."""
    if not path.startswith(API_PREFIX):
        return None

    if method == "POST" and path == "/api/v1/auth/login":
        return RateLimitRule("auth_login", 5, 60)
    if method == "POST" and path == "/api/v1/auth/register":
        return RateLimitRule("auth_register", 10, 60)
    if path.startswith("/api/v1/auth/oauth"):
        return RateLimitRule("auth_oauth", 30, 60)
    if path.startswith("/api/v1/auth"):
        return RateLimitRule("auth_other", 60, 60)

    if method == "GET" and path.startswith("/api/v1/me"):
        return RateLimitRule("me_read", 120, 60)
    if method in {"POST", "DELETE"} and path.startswith("/api/v1/me/avatar"):
        return RateLimitRule("me_avatar_write", 20, 60)
    if path.startswith("/api/v1/me"):
        return RateLimitRule("me_write", 40, 60)

    if path.startswith("/api/v1/admin"):
        return RateLimitRule("admin", 30, 60)

    return RateLimitRule("api_default", 120, 60)


async def get_redis_client() -> Redis:
    """Lazily create shared Redis client for rate-limit counters."""
    global _redis_client
    if _redis_client is None:
        _redis_client = from_url(
            settings.redis_url,
            encoding="utf-8",
            decode_responses=True,
            socket_connect_timeout=0.2,
            socket_timeout=0.2,
            retry_on_timeout=False,
        )
    return _redis_client


async def check_rate_limit(request: Request, request_id: str) -> dict[str, Any] | None:
    """Consume fixed-window Redis counter and return metadata when exceeded."""
    if not settings.rate_limit_enabled:
        return None

    rule = rule_for_request(request.method, request.url.path)
    if rule is None:
        return None

    now = int(time())
    bucket = now // rule.window_seconds
    client_id = get_client_ip(request)
    key = f"rl:{rule.name}:{client_id}:{bucket}"

    try:
        redis = await get_redis_client()
        current = await asyncio.wait_for(redis.incr(key), timeout=0.25)
        if current == 1:
            await asyncio.wait_for(redis.expire(key, rule.window_seconds + 2), timeout=0.25)
    except (RedisError, TimeoutError, asyncio.TimeoutError) as exc:
        log_rate_limit_redis_error(request, request_id, type(exc).__name__)
        return None

    if current <= rule.limit:
        return None

    retry_after = max(1, rule.window_seconds - (now % rule.window_seconds))
    return {
        "rule_name": rule.name,
        "limit": rule.limit,
        "window_seconds": rule.window_seconds,
        "current": current,
        "retry_after": retry_after,
    }


async def close_rate_limit_client() -> None:
    """Close shared Redis client gracefully on app shutdown."""
    global _redis_client
    if _redis_client is not None:
        await _redis_client.aclose()
        _redis_client = None
