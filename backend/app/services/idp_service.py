"""OAuth IDP service: registration of third-party apps, authorize/consent/exchange flow.

This module turns Authicer into an OAuth-style Identity Provider for external
applications ("App B"). Two intents are supported:

- `register`: bind a device fingerprint to a (client_id, external_login) pair.
- `verify`:   check whether a fingerprint matches a previously registered device.

The flow has three stages:

1. App B browser redirects to /idp/consent with `client_id`, `redirect_uri`,
   `login`, `intent`, `state`. The Authicer SPA calls `POST /api/v1/idp/authorize`,
   which validates inputs (`prepare_authorize_request`) and returns a
   short-lived `request_id` representing a draft `OAuthIdpCode` row.
2. The SPA collects the fingerprint via FingerprintJS and calls
   `POST /api/v1/idp/consent` with the `request_id`. `submit_consent` finalizes
   the draft row, fills in `result`, generates a one-time `code`, stores its
   SHA-256 in `code_hash` and returns the absolute `redirect_url?code&state`.
3. App B backend calls `POST /api/v1/idp/exchange` with client credentials and
   the `code`. `exchange_code` validates credentials, marks the code redeemed,
   and returns the `result`.

Codes never leave the database in plaintext — only SHA-256 digests are stored.
Client secrets are bcrypt-hashed (same approach as `api_keys.secret_hash`).
"""

from __future__ import annotations

import hashlib
import logging
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any
from urllib.parse import urlencode, urlparse, urlunparse
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import AppError
from app.core.security import hash_password, verify_password
from app.models.oauth_idp import (
    OAuthIdpApp,
    OAuthIdpCode,
    OAuthIdpCodeKind,
    OAuthIdpDevice,
    OAuthIdpIdentity,
)
from app.models.device import DeviceStatus
from app.models.user import User
from app.schemas.idp import (
    IdpAppPublicOut,
    IdpAuthorizeOut,
    IdpConsentOut,
    IdpExchangeOut,
    OAuthAppCreateIn,
    OAuthAppOut,
    OAuthAppUpdateIn,
)
from app.services.notify_service import IncidentType, NotificationType, notify

logger = logging.getLogger(__name__)


CLIENT_ID_BYTES = 16
CLIENT_SECRET_BYTES = 32
CODE_BYTES = 32


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _sha256(value: str) -> bytes:
    return hashlib.sha256(value.encode("utf-8")).digest()


def _normalize_login(login: str) -> str:
    return login.strip()


def _to_app_out(app: OAuthIdpApp) -> OAuthAppOut:
    return OAuthAppOut(
        id=app.id,
        client_id=app.client_id,
        name=app.name,
        description=app.description,
        homepage_url=app.homepage_url,
        redirect_uris=list(app.redirect_uris or []),
        allowed_origins=list(app.allowed_origins or []),
        client_secret_hint=app.client_secret_hint,
        created_at=app.created_at,
        revoked_at=app.revoked_at,
    )


def _to_public_out(app: OAuthIdpApp) -> IdpAppPublicOut:
    return IdpAppPublicOut(
        client_id=app.client_id,
        name=app.name,
        description=app.description,
        homepage_url=app.homepage_url,
    )


# ---------------------------------------------------------------------------
# Application management (used by `/me/oauth-apps`).
# ---------------------------------------------------------------------------


def list_apps(db: Session, owner: User) -> list[OAuthAppOut]:
    rows = (
        db.query(OAuthIdpApp)
        .filter(OAuthIdpApp.owner_user_id == owner.id)
        .order_by(OAuthIdpApp.created_at.desc())
        .all()
    )
    return [_to_app_out(a) for a in rows]


def _generate_client_id() -> str:
    return "app_" + secrets.token_hex(CLIENT_ID_BYTES)


def _generate_client_secret() -> str:
    return secrets.token_hex(CLIENT_SECRET_BYTES)


def create_app(db: Session, owner: User, payload: OAuthAppCreateIn) -> tuple[OAuthAppOut, str]:
    """Create a new OAuth IDP application. Returns the model + plaintext secret (show once)."""

    for _ in range(8):
        client_id = _generate_client_id()
        client_secret = _generate_client_secret()
        secret_hash = hash_password(client_secret)
        secret_hint = client_secret[:4]
        app = OAuthIdpApp(
            owner_user_id=owner.id,
            client_id=client_id,
            client_secret_hash=secret_hash,
            client_secret_hint=secret_hint,
            name=payload.name.strip(),
            description=(payload.description or "").strip() or None,
            homepage_url=str(payload.homepage_url) if payload.homepage_url else None,
            redirect_uris=[str(u) for u in payload.redirect_uris],
            allowed_origins=[str(u) for u in payload.allowed_origins],
        )
        try:
            db.add(app)
            db.commit()
            db.refresh(app)
        except IntegrityError:
            db.rollback()
            continue
        return _to_app_out(app), client_secret

    raise AppError("SERVER_ERROR", "Could not allocate a unique client_id.", 500)


def _load_owned_app(db: Session, owner: User, app_id: UUID) -> OAuthIdpApp:
    app = (
        db.query(OAuthIdpApp)
        .filter(OAuthIdpApp.id == app_id, OAuthIdpApp.owner_user_id == owner.id)
        .first()
    )
    if not app:
        raise AppError("IDP_APP_NOT_FOUND", "OAuth application not found.", 404)
    return app


def update_app(db: Session, owner: User, app_id: UUID, payload: OAuthAppUpdateIn) -> OAuthAppOut:
    app = _load_owned_app(db, owner, app_id)
    if app.revoked_at is not None:
        raise AppError("IDP_APP_REVOKED", "OAuth application is revoked.", 409)
    if payload.name is not None:
        app.name = payload.name.strip()
    if payload.description is not None:
        app.description = (payload.description or "").strip() or None
    if payload.homepage_url is not None:
        app.homepage_url = str(payload.homepage_url)
    if payload.redirect_uris is not None:
        app.redirect_uris = [str(u) for u in payload.redirect_uris]
    if payload.allowed_origins is not None:
        app.allowed_origins = [str(u) for u in payload.allowed_origins]
    db.commit()
    db.refresh(app)
    return _to_app_out(app)


def revoke_app(db: Session, owner: User, app_id: UUID) -> None:
    app = _load_owned_app(db, owner, app_id)
    if app.revoked_at is not None:
        return
    app.revoked_at = _utc_now()
    db.commit()


def rotate_app_secret(db: Session, owner: User, app_id: UUID) -> tuple[OAuthAppOut, str]:
    app = _load_owned_app(db, owner, app_id)
    if app.revoked_at is not None:
        raise AppError("IDP_APP_REVOKED", "OAuth application is revoked.", 409)
    client_secret = _generate_client_secret()
    app.client_secret_hash = hash_password(client_secret)
    app.client_secret_hint = client_secret[:4]
    db.commit()
    db.refresh(app)
    return _to_app_out(app), client_secret


# ---------------------------------------------------------------------------
# Public lookup for consent page.
# ---------------------------------------------------------------------------


def get_public_app(db: Session, client_id: str) -> IdpAppPublicOut:
    app = _load_active_app_by_client_id(db, client_id)
    return _to_public_out(app)


def _load_active_app_by_client_id(db: Session, client_id: str) -> OAuthIdpApp:
    app = db.query(OAuthIdpApp).filter(OAuthIdpApp.client_id == client_id).first()
    if not app:
        raise AppError("IDP_INVALID_CLIENT", "Unknown client_id.", 400)
    if app.revoked_at is not None:
        raise AppError("IDP_APP_REVOKED", "OAuth application is revoked.", 403)
    return app


# ---------------------------------------------------------------------------
# Authorize: validate request + persist a draft code row.
# ---------------------------------------------------------------------------


def _validate_redirect_uri(app: OAuthIdpApp, redirect_uri: str) -> None:
    allowed = set(app.redirect_uris or [])
    if redirect_uri not in allowed:
        raise AppError("IDP_INVALID_REDIRECT_URI", "redirect_uri is not in the allowlist.", 400)


def prepare_authorize_request(
    db: Session,
    *,
    client_id: str,
    redirect_uri: str,
    login: str,
    intent: str,
    state: str | None,
) -> IdpAuthorizeOut:
    """Validate /idp/authorize inputs and persist a draft code row.

    Returns a `request_id` (= OAuthIdpCode.id). At this point `code_hash` is set
    to a placeholder derived from the row id and the result is empty: the row is
    finalized only after the user submits consent.
    """

    app = _load_active_app_by_client_id(db, client_id)
    _validate_redirect_uri(app, redirect_uri)

    try:
        kind = OAuthIdpCodeKind(intent)
    except ValueError as exc:
        raise AppError("VALIDATION_ERROR", "intent must be 'register' or 'verify'.", 400) from exc

    external_login = _normalize_login(login)
    if not external_login:
        raise AppError("VALIDATION_ERROR", "login must not be empty.", 400)

    ttl = max(int(settings.idp_request_ttl_seconds), 60)
    expires_at = _utc_now() + timedelta(seconds=ttl)

    # Reserve a row with a unique placeholder code_hash (request_id == row id).
    # The real code_hash is written during /idp/consent. Using a UUID-derived
    # placeholder keeps the UNIQUE(code_hash) invariant satisfied without leaking
    # any sensitive value.
    draft = OAuthIdpCode(
        app_id=app.id,
        code_hash=hashlib.sha256(f"draft:{secrets.token_hex(16)}".encode()).digest(),
        kind=kind,
        external_login=external_login,
        redirect_uri=redirect_uri,
        state=state,
        expires_at=expires_at,
    )
    db.add(draft)
    db.commit()
    db.refresh(draft)
    return IdpAuthorizeOut(
        status="200",
        request_id=draft.id,
        intent=kind.value,  # type: ignore[arg-type]
        external_login=external_login,
        app=_to_public_out(app),
        expires_at=draft.expires_at,
    )


# ---------------------------------------------------------------------------
# Consent: collect fingerprint, finalize the code row, return redirect URL.
# ---------------------------------------------------------------------------


def _get_or_create_identity(
    db: Session,
    *,
    app: OAuthIdpApp,
    external_login: str,
    linked_user_id: UUID | None,
) -> OAuthIdpIdentity:
    identity = (
        db.query(OAuthIdpIdentity)
        .filter(
            OAuthIdpIdentity.app_id == app.id,
            OAuthIdpIdentity.external_login == external_login,
        )
        .first()
    )
    if identity is None:
        identity = OAuthIdpIdentity(
            app_id=app.id,
            external_login=external_login,
            linked_user_id=linked_user_id,
        )
        db.add(identity)
        db.flush()
    elif linked_user_id is not None and identity.linked_user_id != linked_user_id:
        identity.linked_user_id = linked_user_id
    return identity


def _build_redirect_url(redirect_uri: str, code: str, state: str | None) -> str:
    """Append code/state to redirect_uri preserving existing query string."""
    parsed = urlparse(redirect_uri)
    params: list[tuple[str, str]] = []
    if parsed.query:
        params.append(("__existing__", parsed.query))
    qs_parts = []
    if parsed.query:
        qs_parts.append(parsed.query)
    new_params = {"code": code}
    if state is not None:
        new_params["state"] = state
    qs_parts.append(urlencode(new_params))
    new_query = "&".join(p for p in qs_parts if p)
    return urlunparse(parsed._replace(query=new_query))


def _record_verify_failure(
    db: Session,
    *,
    identity: OAuthIdpIdentity,
    app: OAuthIdpApp,
    external_login: str,
) -> None:
    """Log incident when verify fails for a linked Authicer user.

    Anonymous identities (without `linked_user_id`) currently cannot store
    incidents because `incidents.user_id` is NOT NULL.
    """
    if identity.linked_user_id is None:
        logger.info(
            "idp_verify_failure_anonymous app=%s external_login=%s",
            app.client_id,
            external_login,
        )
        return
    try:
        notify(
            db,
            "IDP device fingerprint verification failed",
            NotificationType.WARNING,
            identity.linked_user_id,
            IncidentType.FINGERPRINT_VERIFICATION_FAILURE,
            {
                "client_id": app.client_id,
                "app_name": app.name,
                "external_login": external_login,
            },
        )
    except AppError:
        logger.exception("idp_verify_failure_notify_failed")


def submit_consent(
    db: Session,
    *,
    request_id: UUID,
    fingerprint: str,
    consent: bool,
    link_to_account: bool,
    current_user: User | None,
) -> IdpConsentOut:
    draft = db.query(OAuthIdpCode).filter(OAuthIdpCode.id == request_id).first()
    if draft is None:
        raise AppError("IDP_INVALID_CODE", "Authorization request not found.", 404)
    if draft.result is not None:
        raise AppError("IDP_CODE_ALREADY_REDEEMED", "Authorization request already finalized.", 409)
    if draft.expires_at <= _utc_now():
        raise AppError("IDP_CODE_EXPIRED", "Authorization request expired.", 410)

    app = db.query(OAuthIdpApp).filter(OAuthIdpApp.id == draft.app_id).first()
    if app is None or app.revoked_at is not None:
        raise AppError("IDP_APP_REVOKED", "OAuth application is revoked.", 403)

    if not consent:
        raise AppError("IDP_CONSENT_DENIED", "User declined consent.", 400)

    fp = fingerprint.strip()
    if not fp:
        raise AppError("VALIDATION_ERROR", "fingerprint must not be empty.", 400)
    fp_hash = _sha256(fp)

    linked_user_id = current_user.id if (link_to_account and current_user is not None) else None
    identity = _get_or_create_identity(
        db,
        app=app,
        external_login=draft.external_login,
        linked_user_id=linked_user_id,
    )

    result: dict[str, Any]
    if draft.kind == OAuthIdpCodeKind.register:
        existing = (
            db.query(OAuthIdpDevice)
            .filter(
                OAuthIdpDevice.identity_id == identity.id,
                OAuthIdpDevice.fingerprint_hash == fp_hash,
            )
            .first()
        )
        if existing is not None:
            existing.status = DeviceStatus.ACTIVE
            existing.last_used_at = _utc_now()
            device = existing
        else:
            device = OAuthIdpDevice(
                identity_id=identity.id,
                fingerprint_hash=fp_hash,
                status=DeviceStatus.ACTIVE,
            )
            db.add(device)
            db.flush()
        result = {
            "device_id": str(device.id),
            "fingerprint_registered": True,
        }
    else:
        device = (
            db.query(OAuthIdpDevice)
            .filter(
                OAuthIdpDevice.identity_id == identity.id,
                OAuthIdpDevice.fingerprint_hash == fp_hash,
                OAuthIdpDevice.status == DeviceStatus.ACTIVE,
            )
            .first()
        )
        if device is not None:
            device.last_used_at = _utc_now()
            result = {"verified": True, "device_id": str(device.id)}
        else:
            result = {"verified": False, "device_id": None}
            _record_verify_failure(
                db,
                identity=identity,
                app=app,
                external_login=draft.external_login,
            )

    # Allocate the one-time exchange code, refresh TTL to short-lived value.
    code_ttl = max(int(settings.idp_code_ttl_seconds), 30)
    for _ in range(8):
        plain_code = secrets.token_hex(CODE_BYTES)
        code_hash = _sha256(plain_code)
        existing_collision = db.query(OAuthIdpCode).filter(OAuthIdpCode.code_hash == code_hash).first()
        if existing_collision is not None and existing_collision.id != draft.id:
            continue
        draft.code_hash = code_hash
        draft.result = result
        draft.expires_at = _utc_now() + timedelta(seconds=code_ttl)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            continue
        break
    else:
        raise AppError("SERVER_ERROR", "Could not allocate a unique authorization code.", 500)

    redirect_url = _build_redirect_url(draft.redirect_uri, plain_code, draft.state)
    return IdpConsentOut(status="200", redirect_url=redirect_url)


# ---------------------------------------------------------------------------
# Exchange: server-to-server code -> result.
# ---------------------------------------------------------------------------


def exchange_code(db: Session, *, client_id: str, client_secret: str, code: str) -> IdpExchangeOut:
    app = db.query(OAuthIdpApp).filter(OAuthIdpApp.client_id == client_id).first()
    if app is None:
        raise AppError("IDP_INVALID_CLIENT", "Unknown client_id.", 401)
    if app.revoked_at is not None:
        raise AppError("IDP_APP_REVOKED", "OAuth application is revoked.", 403)
    if not verify_password(client_secret, app.client_secret_hash):
        raise AppError("IDP_INVALID_CLIENT", "Invalid client credentials.", 401)

    code_hash = _sha256(code.strip())
    row = (
        db.query(OAuthIdpCode)
        .filter(OAuthIdpCode.code_hash == code_hash, OAuthIdpCode.app_id == app.id)
        .first()
    )
    if row is None:
        raise AppError("IDP_INVALID_CODE", "Authorization code not found.", 400)
    if row.result is None:
        # Draft code that was never finalized through /idp/consent.
        raise AppError("IDP_INVALID_CODE", "Authorization code not finalized.", 400)
    if row.redeemed_at is not None:
        raise AppError("IDP_CODE_ALREADY_REDEEMED", "Authorization code already used.", 409)
    if row.expires_at <= _utc_now():
        raise AppError("IDP_CODE_EXPIRED", "Authorization code expired.", 410)

    row.redeemed_at = _utc_now()
    db.commit()

    result = row.result or {}
    verified = result.get("verified") if row.kind == OAuthIdpCodeKind.verify else None
    fp_registered = result.get("fingerprint_registered") if row.kind == OAuthIdpCodeKind.register else None
    device_id_raw = result.get("device_id")
    device_id = UUID(device_id_raw) if device_id_raw else None

    return IdpExchangeOut(
        status="200",
        kind=row.kind.value,  # type: ignore[arg-type]
        client_id=app.client_id,
        external_login=row.external_login,
        verified=verified,
        device_id=device_id,
        fingerprint_registered=fp_registered,
    )


# ---------------------------------------------------------------------------
# Maintenance.
# ---------------------------------------------------------------------------


def purge_expired_codes(db: Session) -> int:
    """Remove expired and redeemed-long-ago authorization codes."""
    now = _utc_now()
    cutoff = now - timedelta(hours=24)
    stmt = select(OAuthIdpCode).where(
        (OAuthIdpCode.expires_at < now) | ((OAuthIdpCode.redeemed_at != None) & (OAuthIdpCode.redeemed_at < cutoff))  # noqa: E711
    )
    rows = db.scalars(stmt).all()
    for r in rows:
        db.delete(r)
    if rows:
        db.commit()
    return len(rows)
