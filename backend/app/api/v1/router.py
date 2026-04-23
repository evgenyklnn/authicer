from fastapi import APIRouter

from app.api.v1 import auth, me, oauth, totp, keys, fingerprint, admin

# Router for all API v1
# Connected in main with prefix /api/v1
api_v1_router = APIRouter()
api_v1_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_v1_router.include_router(oauth.router, prefix="/auth", tags=["oauth"])
api_v1_router.include_router(totp.router, prefix="/auth", tags=["totp"])
api_v1_router.include_router(fingerprint.router, prefix="/auth", tags=["fingerprint"])
api_v1_router.include_router(me.router, tags=["me"])
api_v1_router.include_router(keys.router, prefix="/me", tags=["keys"])
api_v1_router.include_router(admin.router, prefix="/admin", tags=["admin"])

# Health check route
@api_v1_router.get("/health")
def health() -> dict[str, str]:
    """Simple liveness check for API availability"""
    return {"status": "ok"}
