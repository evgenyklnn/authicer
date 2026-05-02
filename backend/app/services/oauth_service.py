from __future__ import annotations

from datetime import datetime, timedelta, timezone

import httpx
import jwt
from authlib.common.errors import AuthlibBaseError
from authlib.integrations.httpx_client import OAuth2Client
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import AppError
from app.core.oauth_providers import OAUTH_PROVIDERS, OAuthProviderMeta
from app.core.security import create_access_token
from app.models.user import User


def oauth_state_jwt(provider: str) -> str:
    now = datetime.now(timezone.utc)
    exp = now + timedelta(minutes=settings.oauth_state_expire_minutes)
    payload = {
        "typ": "oauth_state",
        "provider": provider,
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm="HS256")


def read_oauth_state(state: str) -> str:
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
    return str(payload["provider"])


def credentials(provider_id: str) -> tuple[OAuthProviderMeta, str, str]:
    meta = OAUTH_PROVIDERS.get(provider_id)
    if meta is None:
        raise AppError(
            "OAUTH_UNKNOWN_PROVIDER",
            f"Unknown OAuth provider: {provider_id}.",
            404,
        )
    if provider_id == "google":
        cid, secret = settings.oauth_google_client_id, settings.oauth_google_client_secret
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


def google_email(access_token: str) -> str:
    with httpx.Client(timeout=30.0) as client:
        r = client.get(
            "https://openidconnect.googleapis.com/v1/userinfo",
            headers={"Authorization": f"Bearer {access_token}"},
        )
    if r.status_code != 200:
        raise AppError(
            "OAUTH_USERINFO_FAILED",
            "Failed to load user profile from Google.",
            502,
        )
    data = r.json()
    email = data.get("email")
    if not isinstance(email, str) or not email.strip():
        raise AppError(
            "OAUTH_EMAIL_REQUIRED",
            "Provider did not return an email address.",
            400,
        )
    return email.strip().lower()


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
    if provider_id == "google":
        return google_email(access_token)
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


def complete_oauth_login(db: Session, code: str, state: str) -> str:
    provider_id = read_oauth_state(state)
    meta, client_id, client_secret = credentials(provider_id)
    access_token = exchange_code(meta, client_id, client_secret, code)
    email = email_for_provider(provider_id, access_token)
    user = get_or_create_user(db, email)
    user.last_login_at = datetime.now(timezone.utc)
    db.add(user)
    db.commit()
    db.refresh(user)
    return create_access_token(user.id, user.email, user.role)
