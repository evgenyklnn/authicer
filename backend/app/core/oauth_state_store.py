"""OAuth state for Telegram (short `state` param) via HMAC-signed payload — no Redis required."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time

from app.core.config import settings
from app.core.exceptions import AppError

_MAC_LEN = 16


def _signing_key() -> bytes:
    return hashlib.sha256(settings.jwt_secret_key.encode("utf-8")).digest()


def issue_telegram_oauth_state(*, code_verifier: str) -> str:
    """Return a short signed state embedding the PKCE verifier (Telegram length limit)."""
    exp = int(time.time()) + settings.oauth_state_expire_minutes * 60
    raw = json.dumps({"p": "telegram", "e": exp, "v": code_verifier}, separators=(",", ":")).encode(
        "utf-8"
    )
    mac = hmac.new(_signing_key(), raw, hashlib.sha256).digest()[:_MAC_LEN]
    return base64.urlsafe_b64encode(raw + mac).decode("ascii").rstrip("=")


def parse_telegram_oauth_state(state: str) -> tuple[str, str] | None:
    """Verify signed Telegram state; return (provider, code_verifier) or None if not our format."""
    cleaned = state.strip()
    if not cleaned or "." in cleaned:
        return None
    pad = "=" * (-len(cleaned) % 4)
    try:
        blob = base64.urlsafe_b64decode(cleaned + pad)
    except ValueError:
        return None
    if len(blob) <= _MAC_LEN:
        return None
    raw, got_mac = blob[:-_MAC_LEN], blob[-_MAC_LEN:]
    expected = hmac.new(_signing_key(), raw, hashlib.sha256).digest()[:_MAC_LEN]
    if not hmac.compare_digest(expected, got_mac):
        return None
    try:
        data = json.loads(raw.decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError):
        return None
    if data.get("p") != "telegram":
        return None
    exp = data.get("e")
    verifier = data.get("v")
    if not isinstance(exp, int) or not isinstance(verifier, str) or not verifier:
        return None
    if exp < int(time.time()):
        raise AppError(
            "OAUTH_INVALID_STATE",
            "Invalid or expired OAuth state.",
            400,
        )
    return "telegram", verifier
