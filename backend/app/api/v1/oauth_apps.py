from uuid import UUID

from fastapi import APIRouter

from app.api.deps import CurrentUser, DbSession
from app.schemas.idp import (
    OAuthAppActionResponse,
    OAuthAppCreatedOut,
    OAuthAppCreateIn,
    OAuthAppOut,
    OAuthAppsListResponse,
    OAuthAppUpdateIn,
)
from app.services.idp_service import (
    create_app,
    list_apps,
    revoke_app,
    rotate_app_secret,
    update_app,
)

router = APIRouter()


@router.get("/oauth-apps", response_model=OAuthAppsListResponse)
def oauth_apps_list(db: DbSession, user: CurrentUser) -> OAuthAppsListResponse:
    """List OAuth IDP applications owned by the current user."""
    apps = list_apps(db, user)
    return OAuthAppsListResponse(status="200", apps=apps)


@router.post("/oauth-apps", response_model=OAuthAppCreatedOut)
def oauth_apps_create(payload: OAuthAppCreateIn, db: DbSession, user: CurrentUser) -> OAuthAppCreatedOut:
    """Register a new OAuth IDP application. `client_secret` is returned once."""
    app, secret = create_app(db, user, payload)
    return OAuthAppCreatedOut(status="200", app=app, client_secret=secret)


@router.patch("/oauth-apps/{app_id}", response_model=OAuthAppOut)
def oauth_apps_update(
    app_id: UUID,
    payload: OAuthAppUpdateIn,
    db: DbSession,
    user: CurrentUser,
) -> OAuthAppOut:
    """Update metadata, redirect URIs, or allowed origins of an owned app."""
    return update_app(db, user, app_id, payload)


@router.delete("/oauth-apps/{app_id}", response_model=OAuthAppActionResponse)
def oauth_apps_revoke(app_id: UUID, db: DbSession, user: CurrentUser) -> OAuthAppActionResponse:
    """Soft-revoke an OAuth IDP application (cannot be exchanged anymore)."""
    revoke_app(db, user, app_id)
    return OAuthAppActionResponse(status="200", message="App revoked.")


@router.post("/oauth-apps/{app_id}/secret/rotate", response_model=OAuthAppCreatedOut)
def oauth_apps_rotate_secret(app_id: UUID, db: DbSession, user: CurrentUser) -> OAuthAppCreatedOut:
    """Rotate `client_secret`. The new secret is returned once."""
    app, secret = rotate_app_secret(db, user, app_id)
    return OAuthAppCreatedOut(status="200", app=app, client_secret=secret)
