from fastapi import APIRouter, Header

from uuid import UUID
from app.api.deps import DbSession
from app.services.keys_service import keys_service_get, keys_service_create, keys_service_revoke
from app.schemas.keys import (
    KeysGetResponse,
    KeysCreateRequest, KeysCreateResponse,
    KeysDeleteResponse
)

router = APIRouter()

@router.get("/api-keys", response_model=KeysGetResponse)
def keys_get(db: DbSession, authorization: str = Header(...)) -> KeysGetResponse:
    status, keys = keys_service_get(db, authorization)
    return KeysGetResponse(status=status, keys=keys)

@router.post("/api-keys", response_model=KeysCreateResponse)
def keys_create(body: KeysCreateRequest, db: DbSession, authorization: str = Header(...)) -> KeysCreateResponse:
    status, key, secret = keys_service_create(db, authorization, body.name)
    return KeysCreateResponse(status=status, key=key, secret_key=secret)

@router.delete("/api-keys/{key_id}", response_model=KeysDeleteResponse)
def keys_revoke(db: DbSession, key_id: UUID, authorization: str = Header(...)) -> KeysDeleteResponse:
    status, msg = keys_service_revoke(db, key_id, authorization)
    return KeysDeleteResponse(status=status, message=msg)