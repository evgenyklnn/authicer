from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse

from app.api.deps import DbSession
from app.core.config import settings
from app.core.exceptions import AppError
from app.services.oauth_service import build_authorize_redirect_url, complete_oauth_login
from app.services.session_service import create_login_session_and_tokens, set_login_cookies

router = APIRouter()


@router.get("/oauth/{provider}/authorize")
def oauth_authorize(provider: str) -> RedirectResponse:
    """Start OAuth flow and redirect browser to provider authorize URL."""
    url = build_authorize_redirect_url(provider.lower().strip())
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
    """Complete OAuth callback and redirect to frontend with token in hash."""
    if error:
        msg = error_description or error
        raise AppError(
            "OAUTH_DENIED",
            f"OAuth error: {msg}",
            400,
        )
    if not code or not state:
        raise AppError(
            "OAUTH_MISSING_PARAMS",
            "Missing code or state.",
            400,
        )
    user = complete_oauth_login(db, code, state.strip())
    access_token, refresh_token = create_login_session_and_tokens(
        db,
        user=user,
        ip=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )
    base = settings.oauth_success_redirect_url.strip()
    if not base:
        raise AppError(
            "OAUTH_NOT_CONFIGURED",
            "OAUTH_SUCCESS_REDIRECT_URL is not set.",
            503,
        )
    sep = "&" if "#" in base else "#"
    response = RedirectResponse(f"{base}{sep}access_token={access_token}&token_type=bearer", status_code=302)
    set_login_cookies(response, access_token=access_token, refresh_token=refresh_token)
    return response
