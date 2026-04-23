from uuid import UUID

from fastapi import APIRouter, Header

from app.api.deps import DbSession
from app.schemas.keys import (
    KeysCreateRequest, KeysCreateResponse,
    KeysDeleteResponse,
    KeysGetResponse,
)
from app.services.keys_service import keys_service_create, keys_service_get, keys_service_revoke

router = APIRouter()


@router.get("/api-keys", response_model=KeysGetResponse)
def keys_get(db: DbSession, authorization: str = Header(...)) -> KeysGetResponse:
    """List API keys available for the current authenticated user."""
    status, keys = keys_service_get(db, authorization)
    return KeysGetResponse(status=status, keys=keys)


@router.post("/api-keys", response_model=KeysCreateResponse)
def keys_create(body: KeysCreateRequest, db: DbSession, authorization: str = Header(...)) -> KeysCreateResponse:
    """Create API key and return one-time secret material."""
    status, key, secret = keys_service_create(db, authorization, body.name)
    return KeysCreateResponse(status=status, key=key, secret_key=secret)


@router.delete("/api-keys/{key_id}", response_model=KeysDeleteResponse)
def keys_revoke(db: DbSession, key_id: UUID, authorization: str = Header(...)) -> KeysDeleteResponse:
    """Revoke API key by id for current authenticated user."""
    status, msg = keys_service_revoke(db, key_id, authorization)
    return KeysDeleteResponse(status=status, message=msg)