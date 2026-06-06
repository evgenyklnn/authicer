"""
Export OpenAPI 3.0 spec from FastAPI routes into docs/api/swagger.yaml.

Usage (from repo root):
  set DATABASE_URL=postgresql+psycopg://u:p@localhost/db
  set JWT_SECRET_KEY=build-only
  py -3 backend/scripts/build_openapi_spec.py
"""

from __future__ import annotations

import json
import os
import sys
from copy import deepcopy
from pathlib import Path

try:
    import yaml
except ImportError:
    print("PyYAML required: pip install pyyaml", file=sys.stderr)
    sys.exit(1)

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_ROOT = REPO_ROOT / "backend"
sys.path.insert(0, str(BACKEND_ROOT))

os.environ.setdefault("DATABASE_URL", "postgresql+psycopg://build:build@localhost/build")
os.environ.setdefault("JWT_SECRET_KEY", "openapi-build-only")

from app.main import app  # noqa: E402

API_PREFIX = "/api/v1"
OUT_PATH = REPO_ROOT / "docs" / "api" / "swagger.yaml"

_REQUEST_ID_EXAMPLE = "0192a1b2-c3d4-7e8f-9abc-def012345678"
V = "VALIDATION_ERROR"

# HTTP status -> short human title used in the response description.
STATUS_TITLE = {
    "400": "Bad request",
    "401": "Unauthorized",
    "403": "Forbidden",
    "404": "Not found",
    "409": "Conflict",
    "410": "Gone",
    "413": "Payload too large",
    "415": "Unsupported media type",
    "429": "Rate limit exceeded",
    "500": "Internal server error",
}

# Representative human message per error code (used only for response examples).
EXAMPLE_MESSAGE = {
    "VALIDATION_ERROR": "email: value is not a valid email address",
    "USER_ALREADY_EXISTS": "User with this email already exists.",
    "INVALID_CREDENTIALS": "Invalid email or password.",
    "UNAUTHORIZED": "Missing access token.",
    "INVALID_TOKEN": "Invalid or expired token.",
    "USER_NOT_FOUND": "User not found.",
    "USER_BANNED": "User is temporarily banned.",
    "FORBIDDEN": "You do not have permission to access this resource.",
    "PASSWORD_REUSE": "New password must be different from current.",
    "AVATAR_NOT_FOUND": "Avatar not found.",
    "DOCUMENT_NOT_FOUND": "Document not found.",
    "SESSION_NOT_FOUND": "Session not found.",
    "PAYLOAD_TOO_LARGE": "Avatar file is too large. Max size: 2000000 bytes.",
    "UNSUPPORTED_MEDIA_TYPE": "Only JPEG, PNG and WEBP are allowed.",
    "INVALID_AUTH": "Invalid authorization header.",
    "INVALID_KEY_NAME": "API key name is invalid.",
    "KEY_NOT_FOUND": "Key not found or already revoked.",
    "API_KEY_REQUIRED": "Missing X-Api-Key header.",
    "INVALID_API_KEY": "API key is invalid or revoked.",
    "INVALID_ID": "Invalid user_id or key_id format.",
    "DEVICE_NOT_FOUND": "Device not found.",
    "INVALID_TOTP_CODE": "Invalid TOTP code.",
    "INVALID_RECOVERY_CODE": "Invalid recovery code.",
    "TOTP_ALREADY_SETUP": "TOTP is already setup for this user.",
    "TOTP_NOT_SETUP": "TOTP is not set up for this user.",
    "IDP_INVALID_CLIENT": "Unknown client_id.",
    "IDP_APP_NOT_FOUND": "OAuth application not found.",
    "IDP_APP_REVOKED": "OAuth application is revoked.",
    "IDP_INVALID_REDIRECT_URI": "redirect_uri is not in the allowlist.",
    "IDP_INVALID_CODE": "Authorization code not found.",
    "IDP_CODE_EXPIRED": "Authorization code expired.",
    "IDP_CODE_ALREADY_REDEEMED": "Authorization code already used.",
    "IDP_CONSENT_DENIED": "User declined consent.",
    "INVALID_BAN_TIME": "Ban time must be greater than 0.",
    "USER_ALREADY_BANNED": "User is already banned.",
    "USER_ALREADY_ACTIVE": "User is already active.",
    "TARGET_USER_NOT_FOUND": "Target user not found.",
    "INVALID_USER_ID": "Invalid user id.",
    "INVALID_KEY_ID": "Invalid API key ID format.",
    "API_KEY_NOT_FOUND": "API key not found.",
    "RATE_LIMIT_EXCEEDED": "Too many requests. Please retry later.",
    "SERVER_ERROR": "Internal server error.",
}

# Reusable error-code groups.
SESSION_401 = ["UNAUTHORIZED", "INVALID_TOKEN", "USER_NOT_FOUND"]  # cookie/bearer session
BANNED_403 = ["USER_BANNED"]
ADMIN_403 = ["FORBIDDEN", "USER_BANNED"]
KEYS_401 = ["INVALID_AUTH", "INVALID_TOKEN", "USER_NOT_FOUND"]  # Authorization header
DEVICE_401 = ["API_KEY_REQUIRED", "INVALID_API_KEY"]  # X-Api-Key header
DEVICE_SESSION_401 = SESSION_401 + DEVICE_401


def _E(mapping: dict) -> dict:
    """Append the universal rate-limit/server errors to an endpoint error map."""
    out = dict(mapping)
    out.setdefault("429", ["RATE_LIMIT_EXCEEDED"])
    out.setdefault("500", ["SERVER_ERROR"])
    return out


# Accurate per-operation error map: (METHOD, path) -> {status: [error codes]}.
# Derived from the AppError sites actually reachable by each endpoint.
ENDPOINT_ERRORS = {
    # auth
    ("POST", "/auth/register"): _E({"400": [V], "409": ["USER_ALREADY_EXISTS"]}),
    ("POST", "/auth/login"): _E({"400": [V], "401": ["INVALID_CREDENTIALS"]}),
    ("POST", "/auth/refresh"): _E({"401": ["UNAUTHORIZED"]}),
    ("POST", "/auth/logout"): _E({}),
    # oauth (always redirect; only infra errors as JSON)
    ("GET", "/auth/oauth/{provider}/authorize"): _E({}),
    ("GET", "/auth/oauth/callback"): _E({}),
    # totp
    ("POST", "/auth/totp-setup"): _E(
        {"400": [V, "USER_NOT_FOUND"], "401": ["INVALID_TOKEN"], "409": ["TOTP_ALREADY_SETUP"]}
    ),
    ("POST", "/auth/totp-verify"): _E(
        {
            "400": [V, "USER_NOT_FOUND", "TOTP_NOT_SETUP"],
            "401": ["INVALID_TOKEN", "INVALID_TOTP_CODE", "USER_NOT_FOUND"],
        }
    ),
    ("POST", "/auth/totp-recover"): _E(
        {
            "400": [V, "USER_NOT_FOUND", "TOTP_NOT_SETUP"],
            "401": ["INVALID_TOKEN", "INVALID_RECOVERY_CODE", "USER_NOT_FOUND"],
        }
    ),
    ("POST", "/auth/totp-disable"): _E(
        {
            "400": [V, "USER_NOT_FOUND", "TOTP_NOT_SETUP"],
            "401": ["INVALID_TOKEN", "INVALID_RECOVERY_CODE"],
        }
    ),
    # fingerprint (X-Api-Key, sometimes Bearer)
    ("POST", "/auth/device-challenge"): _E(
        {"400": [V], "401": DEVICE_401 + ["USER_NOT_FOUND"], "404": ["DEVICE_NOT_FOUND"]}
    ),
    ("POST", "/auth/device-register"): _E(
        {
            "400": [V, "INVALID_ID"],
            "401": DEVICE_401 + ["UNAUTHORIZED"],
            "403": ["FORBIDDEN"],
            "404": ["KEY_NOT_FOUND"],
            "409": ["USER_ALREADY_EXISTS"],
        }
    ),
    ("GET", "/auth/devices"): _E({"401": DEVICE_SESSION_401, "403": ADMIN_403}),
    ("DELETE", "/auth/devices/{devices_id}"): _E(
        {"400": [V], "401": DEVICE_SESSION_401, "403": ADMIN_403, "404": ["DEVICE_NOT_FOUND"]}
    ),
    # public-fingerprint
    ("POST", "/public/device-challenge"): _E(
        {"400": [V], "401": DEVICE_401 + ["USER_NOT_FOUND"], "404": ["DEVICE_NOT_FOUND"]}
    ),
    ("POST", "/public/device-register"): _E(
        {
            "400": [V, "INVALID_ID"],
            "401": DEVICE_401 + ["UNAUTHORIZED"],
            "403": ["FORBIDDEN"],
            "404": ["KEY_NOT_FOUND"],
            "409": ["USER_ALREADY_EXISTS"],
        }
    ),
    ("GET", "/public/devices"): _E({"401": DEVICE_SESSION_401, "403": ADMIN_403}),
    ("DELETE", "/public/devices/{devices_id}"): _E(
        {"400": [V], "401": DEVICE_SESSION_401, "403": ADMIN_403, "404": ["DEVICE_NOT_FOUND"]}
    ),
    # me
    ("GET", "/me"): _E({"401": SESSION_401, "403": BANNED_403}),
    ("POST", "/me/password"): _E(
        {"400": [V, "PASSWORD_REUSE"], "401": SESSION_401 + ["INVALID_CREDENTIALS"], "403": BANNED_403}
    ),
    ("POST", "/me/avatar"): _E(
        {
            "401": SESSION_401,
            "403": BANNED_403,
            "413": ["PAYLOAD_TOO_LARGE"],
            "415": ["UNSUPPORTED_MEDIA_TYPE"],
        }
    ),
    ("GET", "/me/avatar"): _E({"401": SESSION_401, "403": BANNED_403, "404": ["AVATAR_NOT_FOUND"]}),
    ("DELETE", "/me/avatar"): _E({"401": SESSION_401, "403": BANNED_403, "404": ["AVATAR_NOT_FOUND"]}),
    ("GET", "/me/sessions"): _E({"401": SESSION_401, "403": BANNED_403}),
    ("POST", "/me/sessions/{session_id}/revoke"): _E(
        {"400": [V], "401": SESSION_401, "403": BANNED_403, "404": ["SESSION_NOT_FOUND"]}
    ),
    ("POST", "/me/documents"): _E(
        {"401": SESSION_401, "403": BANNED_403, "413": ["PAYLOAD_TOO_LARGE"]}
    ),
    ("GET", "/me/documents"): _E({"401": SESSION_401, "403": BANNED_403}),
    ("GET", "/me/documents/{document_id}"): _E(
        {"401": SESSION_401, "403": BANNED_403, "404": ["DOCUMENT_NOT_FOUND"]}
    ),
    ("DELETE", "/me/documents/{document_id}"): _E(
        {"401": SESSION_401, "403": BANNED_403, "404": ["DOCUMENT_NOT_FOUND"]}
    ),
    # api keys (Authorization header)
    ("GET", "/me/api-keys"): _E({"400": [V], "401": KEYS_401}),
    ("POST", "/me/api-keys"): _E({"400": [V, "INVALID_KEY_NAME"], "401": KEYS_401}),
    ("DELETE", "/me/api-keys/{key_id}"): _E({"400": [V], "401": KEYS_401, "404": ["KEY_NOT_FOUND"]}),
    # oauth-apps (owner session)
    ("GET", "/me/oauth-apps"): _E({"401": SESSION_401, "403": BANNED_403}),
    ("POST", "/me/oauth-apps"): _E({"400": [V], "401": SESSION_401, "403": BANNED_403}),
    ("PATCH", "/me/oauth-apps/{app_id}"): _E(
        {
            "400": [V],
            "401": SESSION_401,
            "403": BANNED_403,
            "404": ["IDP_APP_NOT_FOUND"],
            "409": ["IDP_APP_REVOKED"],
        }
    ),
    ("DELETE", "/me/oauth-apps/{app_id}"): _E(
        {"400": [V], "401": SESSION_401, "403": BANNED_403, "404": ["IDP_APP_NOT_FOUND"]}
    ),
    ("POST", "/me/oauth-apps/{app_id}/secret/rotate"): _E(
        {
            "400": [V],
            "401": SESSION_401,
            "403": BANNED_403,
            "404": ["IDP_APP_NOT_FOUND"],
            "409": ["IDP_APP_REVOKED"],
        }
    ),
    # idp (App B facing)
    ("GET", "/idp/apps/{client_id}/public"): _E(
        {"400": ["IDP_INVALID_CLIENT"], "403": ["IDP_APP_REVOKED"]}
    ),
    ("POST", "/idp/authorize"): _E(
        {"400": [V, "IDP_INVALID_CLIENT", "IDP_INVALID_REDIRECT_URI"], "403": ["IDP_APP_REVOKED"]}
    ),
    ("POST", "/idp/consent"): _E(
        {
            "400": [V, "IDP_CONSENT_DENIED"],
            "403": ["IDP_APP_REVOKED"],
            "404": ["IDP_INVALID_CODE"],
            "409": ["IDP_CODE_ALREADY_REDEEMED"],
            "410": ["IDP_CODE_EXPIRED"],
        }
    ),
    ("POST", "/idp/exchange"): _E(
        {
            "400": [V, "IDP_INVALID_CODE"],
            "401": ["IDP_INVALID_CLIENT"],
            "403": ["IDP_APP_REVOKED"],
            "409": ["IDP_CODE_ALREADY_REDEEMED"],
            "410": ["IDP_CODE_EXPIRED"],
        }
    ),
    # admin (admin role required)
    ("POST", "/admin/users/{target_user_id}/ban"): _E(
        {
            "400": [V, "INVALID_BAN_TIME"],
            "401": SESSION_401,
            "403": ADMIN_403,
            "404": ["TARGET_USER_NOT_FOUND"],
            "409": ["USER_ALREADY_BANNED"],
        }
    ),
    ("POST", "/admin/users/{target_user_id}/unban"): _E(
        {
            "400": [V],
            "401": SESSION_401,
            "403": ADMIN_403,
            "404": ["TARGET_USER_NOT_FOUND"],
            "409": ["USER_ALREADY_ACTIVE"],
        }
    ),
    ("POST", "/admin/users/{target_user_id}/change_right"): _E(
        {"400": [V], "401": SESSION_401, "403": ADMIN_403, "404": ["TARGET_USER_NOT_FOUND"]}
    ),
    ("DELETE", "/admin/users/{target_user_id}"): _E(
        {"401": SESSION_401, "403": ADMIN_403, "404": ["TARGET_USER_NOT_FOUND"]}
    ),
    ("GET", "/admin/users"): _E({"401": SESSION_401, "403": ADMIN_403}),
    ("POST", "/admin/users/{target_user_id}/sessions/revoke"): _E(
        {"401": SESSION_401, "403": ADMIN_403, "404": ["TARGET_USER_NOT_FOUND"]}
    ),
    ("GET", "/admin/ip-locations"): _E({"401": SESSION_401, "403": ADMIN_403}),
    ("GET", "/admin/incidents"): _E(
        {"400": [V, "INVALID_USER_ID"], "401": SESSION_401, "403": ADMIN_403}
    ),
    ("GET", "/admin/api-keys"): _E({"401": SESSION_401, "403": ADMIN_403}),
    ("DELETE", "/admin/api-keys/{key_id}"): _E(
        {"400": ["INVALID_KEY_ID"], "401": SESSION_401, "403": ADMIN_403, "404": ["API_KEY_NOT_FOUND"]}
    ),
    # health
    ("GET", "/health"): {"500": ["SERVER_ERROR"]},
}

_BINARY_SCHEMA = {"type": "string", "format": "binary"}
_LOCATION_HEADER = {"Location": {"schema": {"type": "string", "format": "uri"}}}

# Success responses FastAPI cannot infer correctly (redirects, binary files, dict bodies).
SUCCESS_OVERRIDES = {
    ("GET", "/auth/oauth/{provider}/authorize"): {
        "302": {
            "description": "Redirect to the OAuth provider authorize URL.",
            "headers": _LOCATION_HEADER,
        }
    },
    ("GET", "/auth/oauth/callback"): {
        "302": {
            "description": (
                "Redirect to the frontend with tokens in the URL fragment on success, "
                "or back to the login page with `oauth_error`/`oauth_message` query params."
            ),
            "headers": _LOCATION_HEADER,
        }
    },
    ("GET", "/me/avatar"): {
        "200": {
            "description": "Avatar image stream.",
            "content": {
                "image/jpeg": {"schema": _BINARY_SCHEMA},
                "image/png": {"schema": _BINARY_SCHEMA},
                "image/webp": {"schema": _BINARY_SCHEMA},
            },
        }
    },
    ("GET", "/me/documents/{document_id}"): {
        "200": {
            "description": "Document file stream (served as an attachment).",
            "content": {"application/octet-stream": {"schema": _BINARY_SCHEMA}},
        }
    },
    ("POST", "/me/documents"): {
        "201": {
            "description": "Document uploaded.",
            "content": {
                "application/json": {"schema": {"$ref": "#/components/schemas/DocumentUploadResponse"}}
            },
        }
    },
}

# Per-endpoint example message override: (METHOD, path, status) -> message.
EXAMPLE_OVERRIDES = {
    # Documents have no in-app size cap; a 413 would come from the proxy/body limit.
    ("POST", "/me/documents", "413"): "Uploaded file is too large.",
}

# Device endpoints authenticate via the composite `X-Api-Key` header.
DEVICE_APIKEY_ONLY = {
    ("POST", "/public/device-challenge"),
    ("POST", "/public/device-register"),
    ("POST", "/auth/device-challenge"),
    ("POST", "/auth/device-register"),
}
DEVICE_APIKEY_AND_SESSION = {
    ("GET", "/public/devices"),
    ("DELETE", "/public/devices/{devices_id}"),
    ("GET", "/auth/devices"),
    ("DELETE", "/auth/devices/{devices_id}"),
}


def _strip_api_prefix(paths: dict) -> dict:
    out: dict = {}
    for path, item in paths.items():
        if path.startswith(API_PREFIX):
            path = path[len(API_PREFIX) :] or "/"
        out[path] = item
    return out


def _error_response(status: str, codes: list[str]) -> dict:
    """Build an error response object whose description lists the real error codes."""
    primary = codes[0]
    desc = f"{STATUS_TITLE[status]} (" + ", ".join(f"`{c}`" for c in codes) + ")"
    resp = {
        "description": desc,
        "content": {
            "application/json": {
                "schema": {"$ref": "#/components/schemas/ErrorResponse"},
                "example": {
                    "error": {
                        "code": primary,
                        "message": EXAMPLE_MESSAGE.get(primary, primary),
                        "requestId": _REQUEST_ID_EXAMPLE,
                    }
                },
            }
        },
    }
    if status == "429":
        resp["headers"] = {"X-Request-Id": {"schema": {"type": "string", "format": "uuid"}}}
    return resp


def _apply_endpoint_responses(path: str, method: str, operation: dict) -> None:
    """Replace generic responses with accurate per-endpoint success + error responses."""
    key = (method.upper(), path)
    responses = operation.setdefault("responses", {})
    responses.pop("422", None)

    override = SUCCESS_OVERRIDES.get(key)
    if override:
        for code in list(responses):
            if code[:1] in {"2", "3"}:
                responses.pop(code)
        for code, body in override.items():
            responses[code] = deepcopy(body)

    errmap = ENDPOINT_ERRORS.get(key)
    if errmap is None:
        # Safe default for any newly added authenticated endpoint.
        errmap = _E({"401": SESSION_401, "403": BANNED_403})
    for status, codes in errmap.items():
        resp = _error_response(status, codes)
        msg = EXAMPLE_OVERRIDES.get((key[0], key[1], status))
        if msg:
            resp["content"]["application/json"]["example"]["error"]["message"] = msg
        responses[status] = resp


def _apply_security(path: str, method: str, operation: dict) -> None:
    """Attach the X-Api-Key security scheme to device endpoints."""
    key = (method.upper(), path)
    if key in DEVICE_APIKEY_ONLY:
        operation["security"] = [{"ApiKey": []}]
    elif key in DEVICE_APIKEY_AND_SESSION:
        operation["security"] = [{"ApiKey": [], "BearerAuth": []}]


def _enhance_spec(spec: dict) -> dict:
    spec["openapi"] = "3.0.3"
    spec["info"] = {
        "title": "Authicer API",
        "version": "0.2.0",
        "description": (
            "HTTP API сервиса Authicer (адаптивная аутентификация).\n\n"
            "**Аутентификация:**\n"
            "- `Authorization: Bearer <access_token>`\n"
            "- Cookies `authicer_access` / `authicer_refresh` (браузерные сценарии)\n"
            "- Заголовок `X-Api-Key` (составной ключ устройства) для `/public/*` и `/auth/device-*`\n\n"
            "**Ошибки:** `{ \"error\": { \"code\", \"message\", \"requestId\" } }`, заголовок `X-Request-Id`.\n"
            "Коды: `backend/docs/api-errors.md`.\n\n"
            "**Fingerprint:** поле `status` в теле `\"200\"` | `\"202\"` — не HTTP-статус."
        ),
        "contact": {"name": "Authicer"},
        "license": {"name": "Proprietary"},
    }
    spec["servers"] = [
        {"url": "http://localhost/api/v1", "description": "Docker Compose (nginx → backend)"},
        {"url": "http://127.0.0.1:8000/api/v1", "description": "Local uvicorn"},
    ]
    spec["paths"] = _strip_api_prefix(spec.get("paths", {}))
    # Service root is outside /api/v1 — not part of versioned API surface.
    spec["paths"].pop("/", None)

    components = spec.setdefault("components", {})
    schemas = components.setdefault("schemas", {})
    schemas["ErrorBody"] = {
        "type": "object",
        "required": ["code", "message", "requestId"],
        "properties": {
            "code": {"type": "string", "example": "INVALID_CREDENTIALS"},
            "message": {"type": "string", "example": "Invalid email or password."},
            "requestId": {"type": "string", "format": "uuid"},
        },
    }
    schemas["ErrorResponse"] = {
        "type": "object",
        "required": ["error"],
        "properties": {"error": {"$ref": "#/components/schemas/ErrorBody"}},
    }
    # Upload-document response is a plain dict in code; declare an explicit schema.
    schemas.setdefault(
        "DocumentUploadResponse",
        {
            "type": "object",
            "required": ["status", "document"],
            "properties": {
                "status": {"type": "string"},
                "document": {"$ref": "#/components/schemas/DocumentOut"},
            },
        },
    )
    components.pop("responses", None)

    security_schemes = components.setdefault("securitySchemes", {})
    security_schemes["BearerAuth"] = {
        "type": "http",
        "scheme": "bearer",
        "bearerFormat": "JWT",
        "description": "Access JWT (или cookie `authicer_access` в браузере)",
    }
    security_schemes["ApiKey"] = {
        "type": "apiKey",
        "in": "header",
        "name": "X-Api-Key",
        "description": "Составной API-ключ устройства `{name}_{public_id}_{secret}` для device-эндпоинтов",
    }
    for legacy in ("ApiKeySecret", "ApiKeyId", "HTTPBearer"):
        security_schemes.pop(legacy, None)

    def _fix_security(obj: object) -> None:
        if isinstance(obj, dict):
            if "HTTPBearer" in obj:
                obj["BearerAuth"] = obj.pop("HTTPBearer")
            for v in obj.values():
                _fix_security(v)
        elif isinstance(obj, list):
            for item in obj:
                _fix_security(item)

    _fix_security(spec)

    for path, path_item in spec["paths"].items():
        for method, operation in path_item.items():
            if method not in {"get", "post", "put", "patch", "delete", "options", "head"}:
                continue
            _apply_endpoint_responses(path, method, operation)
            _apply_security(path, method, operation)

    # Service root outside versioned API
    spec.setdefault("x-service-root", {"url": "http://localhost/", "health": "/api/v1/health"})

    return spec


def main() -> None:
    raw = app.openapi()
    spec = _enhance_spec(raw)
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with OUT_PATH.open("w", encoding="utf-8") as f:
        yaml.dump(
            spec,
            f,
            allow_unicode=True,
            sort_keys=False,
            default_flow_style=False,
            width=120,
        )
    print(f"Wrote {OUT_PATH} ({OUT_PATH.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
