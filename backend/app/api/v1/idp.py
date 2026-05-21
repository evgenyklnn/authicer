from fastapi import APIRouter, Cookie, Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.api.deps import DbSession, get_current_user
from app.core.exceptions import AppError
from app.models.user import User
from app.schemas.idp import (
    IdpAppPublicOut,
    IdpAuthorizeIn,
    IdpAuthorizeOut,
    IdpConsentIn,
    IdpConsentOut,
    IdpExchangeIn,
    IdpExchangeOut,
)
from app.services.idp_service import (
    exchange_code,
    get_public_app,
    prepare_authorize_request,
    submit_consent,
)

router = APIRouter()

_bearer = HTTPBearer(auto_error=False)
_ACCESS_COOKIE = "authicer_access"


def _optional_current_user(
    db: DbSession,
    creds: HTTPAuthorizationCredentials | None = Depends(_bearer),
    access_cookie: str | None = Cookie(default=None, alias=_ACCESS_COOKIE),
) -> User | None:
    """Resolve the current Authicer user if a valid session exists, else None.

    Used on the consent page to support hybrid identity: if the visitor is
    already signed in to Authicer, they may opt to link their fingerprint to
    the Authicer account; otherwise an anonymous (client_id, login) identity
    is created.
    """
    if not access_cookie and creds is None:
        return None
    try:
        return get_current_user(db, creds=creds, access_cookie=access_cookie)
    except AppError:
        return None


@router.get("/apps/{client_id}/public", response_model=IdpAppPublicOut)
def idp_app_public(client_id: str, db: DbSession) -> IdpAppPublicOut:
    """Public metadata about a registered OAuth IDP application."""
    return get_public_app(db, client_id)


@router.post("/authorize", response_model=IdpAuthorizeOut)
def idp_authorize(payload: IdpAuthorizeIn, db: DbSession) -> IdpAuthorizeOut:
    """Begin an IDP redirect-flow request. Returns a short-lived `request_id`.

    Called by the Authicer SPA on the consent page after parsing the URL params
    sent by App B.
    """
    return prepare_authorize_request(
        db,
        client_id=payload.client_id,
        redirect_uri=payload.redirect_uri,
        login=payload.login,
        intent=payload.intent,
        state=payload.state,
    )


@router.post("/consent", response_model=IdpConsentOut)
def idp_consent(
    payload: IdpConsentIn,
    db: DbSession,
    user: User | None = Depends(_optional_current_user),
) -> IdpConsentOut:
    """Finalize the IDP request: register or verify fingerprint, return redirect URL."""
    return submit_consent(
        db,
        request_id=payload.request_id,
        fingerprint=payload.fingerprint,
        consent=payload.consent,
        link_to_account=payload.link_to_account,
        current_user=user,
    )


@router.post("/exchange", response_model=IdpExchangeOut)
def idp_exchange(payload: IdpExchangeIn, db: DbSession) -> IdpExchangeOut:
    """Server-to-server exchange of a one-time `code` for the request result."""
    return exchange_code(
        db,
        client_id=payload.client_id,
        client_secret=payload.client_secret,
        code=payload.code,
    )
