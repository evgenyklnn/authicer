"""API key context for device routes: SPA build-time key or user composite key."""

from __future__ import annotations

import secrets
from dataclasses import dataclass
from typing import Annotated, Literal

from fastapi import Depends, Header
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import AppError
from app.core.security import parse_composite_api_key, verify_password
from app.db.session import get_db
from app.models.key import ApiKey

_Db = Annotated[Session, Depends(get_db)]


@dataclass(frozen=True)
class DeviceClientAuth:
    kind: Literal["spa", "user"]
    api_key: ApiKey | None


def resolve_user_composite_api_key(db: Session, raw: str) -> ApiKey:
    try:
        name, public_id, secret_hex = parse_composite_api_key(raw)
    except ValueError:
        raise AppError("INVALID_API_KEY", "Invalid API key format.", 401)

    api_key = (
        db.query(ApiKey)
        .filter(
            ApiKey.public_id == public_id,
            ApiKey.name == name,
            ApiKey.revoked_at.is_(None),
        )
        .first()
    )
    if api_key is None:
        raise AppError("INVALID_API_KEY", "API key is invalid or revoked.", 401)

    if not verify_password(secret_hex, api_key.secret_hash):
        raise AppError("INVALID_API_KEY", "API key is invalid or revoked.", 401)

    return api_key


def get_device_client_spa_or_user(
    db: _Db,
    x_api_key: str | None = Header(default=None, alias="X-Api-Key"),
) -> DeviceClientAuth:
    if not x_api_key or not str(x_api_key).strip():
        raise AppError("API_KEY_REQUIRED", "Missing X-Api-Key header.", 401)

    raw = str(x_api_key).strip()
    spa = (settings.spa_client_api_key or "").strip()
    if spa and secrets.compare_digest(raw, spa):
        return DeviceClientAuth("spa", None)

    return DeviceClientAuth("user", resolve_user_composite_api_key(db, raw))


def get_device_client_user_key_only(
    db: _Db,
    x_api_key: str | None = Header(default=None, alias="X-Api-Key"),
) -> DeviceClientAuth:
    if not x_api_key or not str(x_api_key).strip():
        raise AppError("API_KEY_REQUIRED", "Missing X-Api-Key header.", 401)

    raw = str(x_api_key).strip()
    spa = (settings.spa_client_api_key or "").strip()
    if spa and secrets.compare_digest(raw, spa):
        raise AppError(
            "INVALID_API_KEY",
            "Device login requires a user API key, not the SPA client key.",
            401,
        )

    return DeviceClientAuth("user", resolve_user_composite_api_key(db, raw))


DeviceSpaOrUserAuth = Annotated[DeviceClientAuth, Depends(get_device_client_spa_or_user)]
DeviceUserApiKeyAuth = Annotated[DeviceClientAuth, Depends(get_device_client_user_key_only)]
