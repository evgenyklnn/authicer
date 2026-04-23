import base64
from uuid import UUID, uuid4
from sqlalchemy.orm import Session
from app.models.key import ApiKey
from app.models.user import User
from app.schemas.keys import ApiKeyOut
from app.core.exceptions import AppError
from app.core.user_access import ensure_user_not_banned
from datetime import datetime
from app.core.security import get_id_from_token, generate_keys

def _get_authenticated_user(db: Session, authorization: str) -> User:
    if not authorization.startswith("Bearer "):
        raise AppError(
            "INVALID_AUTH",
            "Invalid authorization header",
            401,
        )

    access_token = authorization[7:]
    user_id = get_id_from_token(access_token)
    if not user_id:
        raise AppError(
            "INVALID_TOKEN",
            "Invalid or expired token.",
            401,
        )

    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        raise AppError(
            "USER_NOT_FOUND",
            "User not found",
            401,
        )

    should_reset_ban = ensure_user_not_banned(user.is_active, user.ban_until)
    if should_reset_ban:
        user.is_active = True
        user.ban_until = None
        db.commit()

    return user

def update_key_last_used(db: Session, key_id: UUID):
    db.query(ApiKey).filter(ApiKey.id == key_id).update({"last_used_at": datetime.utcnow()})
    db.commit()

def add_key_to_db(db: Session, user_id: int, name: str, public_key_bytes: bytes) -> ApiKey:
    new_key = ApiKey(
        id=uuid4(),
        user_id=user_id,
        public_key=public_key_bytes,
        name=name,
        created_at=datetime.utcnow(),
        last_used_at=None,
        revoked_at=None,
    )
    db.add(new_key)
    db.commit()
    return new_key

def keys_service_create(db: Session, authorization: str, name: str) -> tuple[str, ApiKeyOut, str]:
    user = _get_authenticated_user(db, authorization)
    
    public_key_bytes, secret_key_b64  = generate_keys()
    api_key = add_key_to_db(db, user.id, name, public_key_bytes)
    
    key_out = ApiKeyOut(
        id=api_key.id,
        name=api_key.name,
        public_key=base64.b64encode(api_key.public_key).decode('utf-8'),
        created_at=api_key.created_at,
        last_used_at=api_key.last_used_at,
    )

    return "200", key_out, secret_key_b64


def keys_service_get(db: Session, authorization: str) -> tuple[str, list[ApiKeyOut]]:
    user = _get_authenticated_user(db, authorization)
    
    try:
        db_keys = db.query(ApiKey).filter(
            ApiKey.user_id == user.id,
            ApiKey.revoked_at.is_(None)
        ).all()
        
        keys_out = []
        for key in db_keys:
            keys_out.append(ApiKeyOut(
                id=key.id,
                name=key.name,
                public_key=base64.b64encode(key.public_key).decode('utf-8'),
                created_at=key.created_at,
                last_used_at=key.last_used_at
            ))
        
        return "200", keys_out
    except:
        raise AppError(
                "SERVER_ERROR",
                "unexpected server error",
                500,
            )

def keys_service_revoke(db: Session, key_id: UUID, authorization: str) -> tuple[str, str]:
    user = _get_authenticated_user(db, authorization)

    key = db.query(ApiKey).filter(
        ApiKey.id == key_id,
        ApiKey.user_id == user.id,
        ApiKey.revoked_at.is_(None)
    ).first()
    if not key:
        raise AppError("KEY_NOT_FOUND", "Key not found or already revoked", 404)
    key.revoked_at = datetime.utcnow()
    db.commit()
    return "200", "ok"
