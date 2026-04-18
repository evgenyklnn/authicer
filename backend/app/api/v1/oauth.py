from fastapi import APIRouter
from fastapi.responses import RedirectResponse

from app.api.deps import DbSession
from app.core.exceptions import AppError
from app.schemas.auth import LoginResponse
from app.services.oauth_service import build_authorize_redirect_url, complete_oauth_login

router = APIRouter()


# start OAuth2/OIDC flow, redirect browser to provider authorize URL (302)
@router.get("/oauth/{provider}/authorize")
def oauth_authorize(provider: str) -> RedirectResponse:
    url = build_authorize_redirect_url(provider.lower().strip())
    return RedirectResponse(url, status_code=302)


# provider redirect_uri, exchange code for tokens, resolve user, return JWT (same shape as password login)
@router.get("/oauth/callback")
def oauth_callback(
    db: DbSession,
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
    error_description: str | None = None,
) -> LoginResponse:
    # user denied consent or provider error
    if error:
        msg = error_description or error
        raise AppError(
            "OAUTH_DENIED",
            f"OAuth error: {msg}",
            400,
        )
    # authorization code grant, code + state required
    if not code or not state:
        raise AppError(
            "OAUTH_MISSING_PARAMS",
            "Missing code or state.",
            400,
        )
    token = complete_oauth_login(db, code, state)
    return LoginResponse(access_token=token, token_type="bearer")
