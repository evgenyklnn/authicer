from fastapi import APIRouter

from app.api.v1 import (
    admin,
    auth,
    fingerprint,
    idp,
    keys,
    me,
    oauth,
    oauth_apps,
    public_fingerprint,
    totp,
)

api_v1_router = APIRouter()
api_v1_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_v1_router.include_router(oauth.router, prefix="/auth", tags=["oauth"])
api_v1_router.include_router(totp.router, prefix="/auth", tags=["totp"])
api_v1_router.include_router(fingerprint.router, prefix="/auth", tags=["fingerprint"])
api_v1_router.include_router(public_fingerprint.router, prefix="/public", tags=["public-fingerprint"])
api_v1_router.include_router(me.router, tags=["me"])
api_v1_router.include_router(keys.router, prefix="/me", tags=["keys"])
api_v1_router.include_router(oauth_apps.router, prefix="/me", tags=["oauth-apps"])
api_v1_router.include_router(idp.router, prefix="/idp", tags=["idp"])
api_v1_router.include_router(admin.router, prefix="/admin", tags=["admin"])

@api_v1_router.get("/health")
def health() -> dict[str, str]:
    """Simple liveness check for API availability"""
    return {"status": "ok"}
