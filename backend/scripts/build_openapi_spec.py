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

ERROR_RESPONSES = {
    "400": {
        "description": "Bad request / validation (`VALIDATION_ERROR`, `INVALID_*`, …)",
        "content": {
            "application/json": {
                "schema": {"$ref": "#/components/schemas/ErrorResponse"},
                "example": {
                    "error": {
                        "code": "VALIDATION_ERROR",
                        "message": "password: Password must contain at least one digit",
                        "requestId": "0192a1b2-c3d4-7e8f-9abc-def012345678",
                    }
                },
            }
        },
    },
    "401": {
        "description": "Unauthorized (`UNAUTHORIZED`, `INVALID_CREDENTIALS`, `INVALID_TOKEN`, …)",
        "content": {
            "application/json": {
                "schema": {"$ref": "#/components/schemas/ErrorResponse"},
            }
        },
    },
    "403": {
        "description": "Forbidden (`FORBIDDEN`, `USER_BANNED`, …)",
        "content": {
            "application/json": {
                "schema": {"$ref": "#/components/schemas/ErrorResponse"},
            }
        },
    },
    "404": {
        "description": "Not found",
        "content": {
            "application/json": {
                "schema": {"$ref": "#/components/schemas/ErrorResponse"},
            }
        },
    },
    "409": {
        "description": "Conflict (`USER_ALREADY_EXISTS`, `TOTP_ALREADY_SETUP`, …)",
        "content": {
            "application/json": {
                "schema": {"$ref": "#/components/schemas/ErrorResponse"},
            }
        },
    },
    "413": {
        "description": "Payload too large (`PAYLOAD_TOO_LARGE`)",
        "content": {
            "application/json": {
                "schema": {"$ref": "#/components/schemas/ErrorResponse"},
            }
        },
    },
    "415": {
        "description": "Unsupported media type (`UNSUPPORTED_MEDIA_TYPE`)",
        "content": {
            "application/json": {
                "schema": {"$ref": "#/components/schemas/ErrorResponse"},
            }
        },
    },
    "429": {
        "description": "Rate limit exceeded (`RATE_LIMIT_EXCEEDED`)",
        "content": {
            "application/json": {
                "schema": {"$ref": "#/components/schemas/ErrorResponse"},
            }
        },
        "headers": {
            "X-Request-Id": {"schema": {"type": "string", "format": "uuid"}},
        },
    },
    "500": {
        "description": "Internal server error (`SERVER_ERROR`)",
        "content": {
            "application/json": {
                "schema": {"$ref": "#/components/schemas/ErrorResponse"},
            }
        },
    },
    "502": {
        "description": "Bad gateway (OAuth upstream failures)",
        "content": {
            "application/json": {
                "schema": {"$ref": "#/components/schemas/ErrorResponse"},
            }
        },
    },
    "503": {
        "description": "Service unavailable (`OAUTH_NOT_CONFIGURED`, …)",
        "content": {
            "application/json": {
                "schema": {"$ref": "#/components/schemas/ErrorResponse"},
            }
        },
    },
}

# Per operation: which error codes apply (merged into responses).
DEFAULT_ERRORS = ["400", "401", "403", "404", "409", "429", "500"]
PUBLIC_ERRORS = ["400", "401", "404", "429", "500"]
AUTH_PUBLIC_ERRORS = ["400", "401", "409", "429", "500"]
ADMIN_ERRORS = ["400", "401", "403", "404", "409", "429", "500"]


def _strip_api_prefix(paths: dict) -> dict:
    out: dict = {}
    for path, item in paths.items():
        if path.startswith(API_PREFIX):
            path = path[len(API_PREFIX) :] or "/"
        out[path] = item
    return out


def _merge_errors(operation: dict, codes: list[str]) -> None:
    responses = operation.setdefault("responses", {})
    responses.pop("422", None)
    for code in codes:
        if code not in responses:
            responses[code] = deepcopy(ERROR_RESPONSES[code])


def _classify_operation(path: str, method: str, operation: dict) -> list[str]:
    tags = operation.get("tags") or []
    if "admin" in tags:
        return ADMIN_ERRORS
    if "public-fingerprint" in tags:
        return PUBLIC_ERRORS
    if path in {"/auth/register"}:
        return AUTH_PUBLIC_ERRORS
    if path.startswith("/auth/") and method in {"post", "get"}:
        if path in {"/auth/login", "/auth/refresh", "/auth/logout"}:
            return ["400", "401", "403", "429", "500"]
        return AUTH_PUBLIC_ERRORS
    if path.startswith("/me/"):
        return DEFAULT_ERRORS
    if path == "/health":
        return ["500"]
    return DEFAULT_ERRORS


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
            "- Заголовки `X-Api-Key-Secret` (+ опционально `X-Api-Key-Id`) для `/public/*`\n\n"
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
    components.pop("responses", None)

    security_schemes = components.setdefault("securitySchemes", {})
    security_schemes["BearerAuth"] = {
        "type": "http",
        "scheme": "bearer",
        "bearerFormat": "JWT",
        "description": "Access JWT (или cookie `authicer_access` в браузере)",
    }
    security_schemes["ApiKeySecret"] = {
        "type": "apiKey",
        "in": "header",
        "name": "X-Api-Key-Secret",
        "description": "Секрет API key (выдаётся один раз при создании ключа)",
    }
    security_schemes["ApiKeyId"] = {
        "type": "apiKey",
        "in": "header",
        "name": "X-Api-Key-Id",
        "description": "UUID ключа (опционально, ускоряет поиск)",
    }
    if "HTTPBearer" in security_schemes:
        del security_schemes["HTTPBearer"]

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
            _merge_errors(operation, _classify_operation(path, method, operation))
            if "public-fingerprint" in (operation.get("tags") or []):
                operation["security"] = [
                    {"ApiKeySecret": []},
                    {"ApiKeySecret": [], "ApiKeyId": []},
                ]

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
