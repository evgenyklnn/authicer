from fastapi import APIRouter
from fastapi.responses import RedirectResponse

from app.api.deps import DbSession
from app.core.config import settings
from app.core.exceptions import AppError
from app.services.oauth_service import build_authorize_redirect_url, complete_oauth_login

router = APIRouter()


@router.get("/oauth/{provider}/authorize")
def oauth_authorize(provider: str) -> RedirectResponse:
    """Start OAuth flow and redirect browser to provider authorize URL."""
    url = build_authorize_redirect_url(provider.lower().strip())
    return RedirectResponse(url, status_code=302)


@router.get("/oauth/callback")
def oauth_callback(
    db: DbSession,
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
    token = complete_oauth_login(db, code, state)
    base = settings.oauth_success_redirect_url.strip()
    if not base:
        raise AppError(
            "OAUTH_NOT_CONFIGURED",
            "OAUTH_SUCCESS_REDIRECT_URL is not set.",
            503,
        )
    sep = "&" if "#" in base else "#"
    return RedirectResponse(f"{base}{sep}access_token={token}&token_type=bearer", status_code=302)
