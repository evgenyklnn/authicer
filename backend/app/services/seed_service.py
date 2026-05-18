import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import hash_password
from app.services.keys_service import add_key_to_db
from app.models.user import User, UserRole
from uuid import UUID

logger = logging.getLogger(__name__)


def seed_admin(db: Session) -> None:
    existing_admin = db.scalars(select(User).where(User.role == UserRole.admin)).first()
    if existing_admin is not None:
        return

    email = settings.seed_admin_email.strip().lower()
    password = settings.seed_admin_password
    if not email:
        logger.info("seed_admin_skipped: SEED_ADMIN_EMAIL is empty")
        return

    user = db.scalars(select(User).where(User.email == email)).first()
    if user is not None:
        user.role = UserRole.admin
        db.commit()
        logger.info("seed_admin_promoted_existing_user: %s", email)
        return

    if not password:
        logger.warning("seed_admin_failed: no existing user for %s and SEED_ADMIN_PASSWORD is empty", email)
        return

    user = User(
        email=email,
        password_hash=hash_password(password),
        role=UserRole.admin,
    )
    db.add(user)
    db.commit()
    logger.info("seed_admin_created: %s", email)

def seed_api_key(db: Session) -> None:
    token = settings.spa_client_api_key.strip("_")
    secret_hex = token[2]
    secret_hash = hash_password(secret_hex)
    secret_hint = secret_hex[:4]
    public_id = token[1]
    
    admin_user = db.query(User).filter(User.email == settings.seed_admin_email).first()
    if not admin_user:
        logger.error("Admin user not found; cannot seed API key")
        return
    #need fix display front token on admin panale, mb оставить так, так как это логично что у админа он должен быть

    try:
        add_key_to_db(
            db,
            admin_user.id,
            token[0],
            public_id,
            secret_hash,
            secret_hint,
            UUID(settings.spa_client_api_key_id)
        )
    except:
        logger.error("seed_api_key error")
