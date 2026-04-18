from fastapi import APIRouter

from app.api.v1 import auth, oauth, totp

# Router for all API v1
# Connected in main with prefix /api/v1
api_v1_router = APIRouter()
api_v1_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_v1_router.include_router(oauth.router, prefix="/auth", tags=["oauth"])
api_v1_router.include_router(totp.router, prefix="/totp", tags=["totp"])

# Health check route
@api_v1_router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
