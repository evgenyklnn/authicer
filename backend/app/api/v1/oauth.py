import logging
from urllib.parse import quote, urlencode

from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse

from app.api.deps import DbSession
from app.core.config import settings
from app.core.exceptions import AppError
from app.services.oauth_service import build_authorize_redirect_url, complete_oauth_login
from app.services.session_service import create_login_session_and_tokens, set_login_cookies

router = APIRouter()
logger = logging.getLogger(__name__)


def _oauth_secure_cookies() -> bool:
    return settings.oauth_callback_url.strip().lower().startswith("https://")


def _oauth_login_page_url() -> str:
    base = settings.oauth_success_redirect_url.strip().rstrip("/")
    if base.endswith("/oauth/success"):
        return f"{base[: -len('/oauth/success')]}/login"
    if base.endswith("/oauth/callback"):
        return f"{base[: -len('/oauth/callback')]}/login"
    return f"{base}/login" if base else "/login"


def _oauth_error_redirect(code: str, message: str) -> RedirectResponse:
    qs = urlencode({"oauth_error": code, "oauth_message": message})
    return RedirectResponse(f"{_oauth_login_page_url()}?{qs}", status_code=302)


def _oauth_success_redirect(access_token: str, refresh_token: str) -> RedirectResponse:
    base = settings.oauth_success_redirect_url.strip()
    if not base:
        raise AppError(
            "OAUTH_NOT_CONFIGURED",
            "OAUTH_SUCCESS_REDIRECT_URL is not set.",
            503,
        )
    fragment = (
        f"access_token={quote(access_token, safe='')}&token_type={quote('bearer', safe='')}"
    )
    sep = "&" if "#" in base else "#"
    response = RedirectResponse(f"{base}{sep}{fragment}", status_code=302)
    set_login_cookies(
        response,
        access_token=access_token,
        refresh_token=refresh_token,
        secure=_oauth_secure_cookies(),
    )
    return response


@router.get("/oauth/{provider}/authorize")
def oauth_authorize(provider: str) -> RedirectResponse:
    """Start OAuth flow and redirect browser to provider authorize URL."""
    try:
        url = build_authorize_redirect_url(provider.lower().strip())
    except AppError as exc:
        return _oauth_error_redirect(exc.code, exc.message)
    return RedirectResponse(url, status_code=302)


@router.get("/oauth/callback")
def oauth_callback(
    db: DbSession,
    request: Request,
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
    error_description: str | None = None,
) -> RedirectResponse:
    """Complete OAuth callback and redirect browser to frontend with token in hash."""
    if error:
        msg = error_description or error
        return _oauth_error_redirect("OAUTH_DENIED", f"OAuth error: {msg}")

    if not code or not state:
        return _oauth_error_redirect("OAUTH_MISSING_PARAMS", "Missing code or state.")

    try:
        user = complete_oauth_login(db, code, state.strip())
        access_token, refresh_token = create_login_session_and_tokens(
            db,
            user=user,
            ip=request.client.host if request.client else None,
            user_agent=request.headers.get("user-agent"),
        )
        return _oauth_success_redirect(access_token, refresh_token)
    except AppError as exc:
        logger.warning("OAuth callback failed: %s %s", exc.code, exc.message)
        return _oauth_error_redirect(exc.code, exc.message)
    except Exception:
        logger.exception("Unhandled OAuth callback error")
        return _oauth_error_redirect(
            "SERVER_ERROR",
            "Sign-in failed. Please try again.",
        )
