from fastapi import APIRouter
from fastapi.responses import RedirectResponse

from app.api.deps import DbSession
from app.core.exceptions import AppError
from app.schemas.auth import LoginResponse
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
) -> LoginResponse:
    """Complete OAuth callback and return app JWT in login response shape."""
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
    return LoginResponse(access_token=token, token_type="bearer")
