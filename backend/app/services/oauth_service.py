from __future__ import annotations

import base64
import hashlib
import re
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any
from urllib.parse import urlencode

import httpx
import jwt
from authlib.common.errors import AuthlibBaseError
from authlib.integrations.httpx_client import OAuth2Client
from jwt import PyJWKClient
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import AppError
from app.core.oauth_state_store import issue_telegram_oauth_state, parse_telegram_oauth_state
from app.core.oauth_providers import (
    OAUTH_PROVIDERS,
    TELEGRAM_JWKS_URL,
    TELEGRAM_OIDC_ISSUER,
    OAuthProviderMeta,
)
from app.models.user import User

_telegram_jwks: PyJWKClient | None = None


def _telegram_jwks_client() -> PyJWKClient:
    global _telegram_jwks
    if _telegram_jwks is None:
        _telegram_jwks = PyJWKClient(TELEGRAM_JWKS_URL, cache_keys=True)
    return _telegram_jwks


def _pkce_challenge(verifier: str) -> str:
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")


def oauth_state_jwt(provider: str, *, code_verifier: str | None = None) -> str:
    now = datetime.now(timezone.utc)
    exp = now + timedelta(minutes=settings.oauth_state_expire_minutes)
    payload: dict[str, Any] = {
        "typ": "oauth_state",
        "provider": provider,
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    if code_verifier:
        payload["cv"] = code_verifier
    return jwt.encode(payload, settings.jwt_secret_key, algorithm="HS256")


def read_oauth_state(state: str) -> tuple[str, str | None]:
    """Resolve OAuth state: signed blob (Telegram) or JWT (GitHub)."""
    telegram = parse_telegram_oauth_state(state)
    if telegram is not None:
        return telegram[0], telegram[1]
    try:
        payload = jwt.decode(state, settings.jwt_secret_key, algorithms=["HS256"])
    except jwt.PyJWTError as e:
        raise AppError(
            "OAUTH_INVALID_STATE",
            "Invalid or expired OAuth state.",
            400,
        ) from e
    if payload.get("typ") != "oauth_state" or not isinstance(payload.get("provider"), str):
        raise AppError(
            "OAUTH_INVALID_STATE",
            "Invalid OAuth state payload.",
            400,
        )
    cv = payload.get("cv")
    verifier = cv if isinstance(cv, str) and cv else None
    return str(payload["provider"]), verifier


def credentials(provider_id: str) -> tuple[OAuthProviderMeta, str, str]:
    meta = OAUTH_PROVIDERS.get(provider_id)
    if meta is None:
        raise AppError(
            "OAUTH_UNKNOWN_PROVIDER",
            f"Unknown OAuth provider: {provider_id}.",
            404,
        )
    if provider_id == "telegram":
        cid, secret = settings.oauth_telegram_client_id, settings.oauth_telegram_client_secret
    elif provider_id == "github":
        cid, secret = settings.oauth_github_client_id, settings.oauth_github_client_secret
    else:
        cid, secret = "", ""
    if not cid or not secret:
        raise AppError(
            "OAUTH_PROVIDER_DISABLED",
            f"OAuth provider '{provider_id}' is not configured.",
            400,
        )
    return meta, cid, secret


def build_authorize_redirect_url(provider_id: str) -> str:
    if not settings.oauth_callback_url.strip():
        raise AppError(
            "OAUTH_NOT_CONFIGURED",
            "OAUTH_CALLBACK_URL is not set.",
            503,
        )
    meta, client_id, _ = credentials(provider_id)
    if provider_id == "telegram":
        verifier = secrets.token_urlsafe(32)
        state = issue_telegram_oauth_state(code_verifier=verifier)
        params = {
            "client_id": client_id,
            "redirect_uri": settings.oauth_callback_url,
            "response_type": "code",
            "scope": meta.scope,
            "state": state,
            "code_challenge": _pkce_challenge(verifier),
            "code_challenge_method": "S256",
        }
        return f"{meta.authorize_url}?{urlencode(params)}"

    state = oauth_state_jwt(provider_id)
    client = OAuth2Client(client_id, scope=meta.scope)
    uri, _ = client.create_authorization_url(
        meta.authorize_url,
        redirect_uri=settings.oauth_callback_url,
        state=state,
    )
    return uri


def exchange_code(meta: OAuthProviderMeta, client_id: str, client_secret: str, code: str) -> str:
    client = OAuth2Client(client_id, client_secret, scope=meta.scope)
    try:
        token = client.fetch_token(
            meta.token_url,
            code=code,
            redirect_uri=settings.oauth_callback_url,
        )
    except AuthlibBaseError as e:
        raise AppError(
            "OAUTH_TOKEN_EXCHANGE_FAILED",
            "Failed to exchange authorization code with the provider.",
            502,
        ) from e
    access = token.get("access_token")
    if not isinstance(access, str):
        raise AppError(
            "OAUTH_TOKEN_EXCHANGE_FAILED",
            "Provider did not return an access_token.",
            502,
        )
    return access


def exchange_telegram_id_token(
    client_id: str,
    client_secret: str,
    code: str,
    code_verifier: str,
) -> dict[str, Any]:
    basic = base64.b64encode(f"{client_id}:{client_secret}".encode()).decode()
    with httpx.Client(timeout=30.0) as client:
        r = client.post(
            "https://oauth.telegram.org/token",
            headers={"Authorization": f"Basic {basic}"},
            data={
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": settings.oauth_callback_url,
                "client_id": client_id,
                "code_verifier": code_verifier,
            },
        )
    if r.status_code != 200:
        raise AppError(
            "OAUTH_TOKEN_EXCHANGE_FAILED",
            "Failed to exchange authorization code with Telegram.",
            502,
        )
    body = r.json()
    id_token = body.get("id_token")
    if not isinstance(id_token, str):
        raise AppError(
            "OAUTH_TOKEN_EXCHANGE_FAILED",
            "Telegram did not return an id_token.",
            502,
        )
    audience: str | int | list[str | int] = client_id
    if client_id.isdigit():
        audience = [client_id, int(client_id)]
    try:
        signing_key = _telegram_jwks_client().get_signing_key_from_jwt(id_token)
        claims = jwt.decode(
            id_token,
            signing_key.key,
            algorithms=["RS256"],
            audience=audience,
            issuer=TELEGRAM_OIDC_ISSUER,
            options={"require": ["exp", "sub"]},
        )
    except jwt.PyJWTError as e:
        raise AppError(
            "OAUTH_USERINFO_FAILED",
            "Invalid Telegram ID token.",
            502,
        ) from e
    if not isinstance(claims, dict):
        raise AppError(
            "OAUTH_USERINFO_FAILED",
            "Invalid Telegram ID token payload.",
            502,
        )
    return claims


def email_from_telegram_claims(claims: dict[str, Any]) -> str:
    """Map Telegram OIDC claims to a stable unique email for User.email."""
    email = claims.get("email")
    if isinstance(email, str) and email.strip():
        return email.strip().lower()

    phone = claims.get("phone_number")
    if isinstance(phone, str) and phone.strip():
        digits = re.sub(r"\D", "", phone)
        if digits:
            return f"+{digits}@telegram.oauth"

    sub = claims.get("sub")
    if sub is None:
        raise AppError(
            "OAUTH_EMAIL_REQUIRED",
            "Telegram did not return a user identifier.",
            400,
        )
    return f"tg_{sub}@telegram.oauth"


def github_email(access_token: str) -> str:
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Accept": "application/vnd.github+json",
    }
    with httpx.Client(timeout=30.0) as client:
        ur = client.get("https://api.github.com/user", headers=headers)
        if ur.status_code != 200:
            raise AppError(
                "OAUTH_USERINFO_FAILED",
                "Failed to load user profile from GitHub.",
                502,
            )
        user = ur.json()
        email = user.get("email")
        if isinstance(email, str) and email.strip():
            return email.strip().lower()
        er = client.get("https://api.github.com/user/emails", headers=headers)
    if er.status_code != 200:
        raise AppError(
            "OAUTH_USERINFO_FAILED",
            "Failed to load emails from GitHub.",
            502,
        )
    emails = er.json()
    if not isinstance(emails, list):
        raise AppError(
            "OAUTH_EMAIL_REQUIRED",
            "Could not parse GitHub email list.",
            400,
        )
    primary_verified = next(
        (
            e.get("email")
            for e in emails
            if isinstance(e, dict) and e.get("primary") and e.get("verified")
        ),
        None,
    )
    any_verified = next(
        (e.get("email") for e in emails if isinstance(e, dict) and e.get("verified")),
        None,
    )
    chosen = primary_verified or any_verified
    if not isinstance(chosen, str) or not chosen.strip():
        raise AppError(
            "OAUTH_EMAIL_REQUIRED",
            "GitHub did not expose a verified email (check scope user:email).",
            400,
        )
    return chosen.strip().lower()


def email_for_provider(provider_id: str, access_token: str) -> str:
    if provider_id == "github":
        return github_email(access_token)
    raise AppError(
        "OAUTH_UNKNOWN_PROVIDER",
        f"Unknown OAuth provider: {provider_id}.",
        404,
    )


def get_or_create_user(db: Session, email: str) -> User:
    user = db.scalars(select(User).where(User.email == email)).first()
    if user is not None:
        if not user.is_active:
            raise AppError(
                "USER_INACTIVE",
                "This account is disabled.",
                403,
            )
        return user
    user = User(email=email, password_hash=None)
    db.add(user)
    try:
        db.commit()
        db.refresh(user)
        return user
    except IntegrityError:
        db.rollback()
        user = db.scalars(select(User).where(User.email == email)).first()
        if user is None:
            raise
        if not user.is_active:
            raise AppError(
                "USER_INACTIVE",
                "This account is disabled.",
                403,
            ) from None
        return user


def complete_oauth_login(db: Session, code: str, state: str) -> User:
    provider_id, code_verifier = read_oauth_state(state)
    meta, client_id, client_secret = credentials(provider_id)

    if provider_id == "telegram":
        if not code_verifier:
            raise AppError(
                "OAUTH_INVALID_STATE",
                "Missing PKCE verifier for Telegram login.",
                400,
            )
        claims = exchange_telegram_id_token(client_id, client_secret, code, code_verifier)
        email = email_from_telegram_claims(claims)
    else:
        access_token = exchange_code(meta, client_id, client_secret, code)
        email = email_for_provider(provider_id, access_token)

    user = get_or_create_user(db, email)
    user.last_login_at = datetime.now(timezone.utc)
    db.add(user)
    db.commit()
    db.refresh(user)
    return user
