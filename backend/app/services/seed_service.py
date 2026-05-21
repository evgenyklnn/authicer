import logging
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import hash_password, parse_composite_api_key
from app.models.key import ApiKey
from app.models.user import User, UserRole
from app.services.keys_service import add_key_to_db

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
    """
    Seed SPA client API key for device/fingerprint routes.
    SPA_CLIENT_API_KEY format: {name}_{public_id}_{secret_hex} (same as user composite keys).
    """
    raw = (settings.spa_client_api_key or "").strip()
    if not raw:
        logger.info("seed_api_key_skipped: SPA_CLIENT_API_KEY is empty")
        return

    key_id_raw = (settings.spa_client_api_key_id or "").strip()
    if not key_id_raw:
        logger.warning("seed_api_key_skipped: SPA_CLIENT_API_KEY_ID is empty")
        return

    try:
        key_id = UUID(key_id_raw)
    except ValueError:
        logger.warning("seed_api_key_skipped: invalid SPA_CLIENT_API_KEY_ID")
        return

    if db.get(ApiKey, key_id) is not None:
        return

    try:
        name, public_id, secret_hex = parse_composite_api_key(raw)
    except ValueError as exc:
        logger.warning("seed_api_key_skipped: invalid SPA_CLIENT_API_KEY (%s)", exc)
        return

    admin_email = settings.seed_admin_email.strip().lower()
    if not admin_email:
        logger.warning("seed_api_key_skipped: SEED_ADMIN_EMAIL is empty")
        return

    admin_user = db.scalars(select(User).where(User.email == admin_email)).first()
    if admin_user is None:
        logger.warning("seed_api_key_skipped: admin user %s not found", admin_email)
        return

    existing_public = db.scalars(select(ApiKey).where(ApiKey.public_id == public_id)).first()
    if existing_public is not None:
        logger.info("seed_api_key_skipped: public_id already exists")
        return

    try:
        add_key_to_db(
            db,
            admin_user.id,
            name,
            public_id,
            hash_password(secret_hex),
            secret_hex[:4],
            key_id,
        )
        logger.info("seed_api_key_created: %s (id=%s)", name, key_id)
        print(f"Seeded API key: {name} (id={key_id})")
    except IntegrityError:
        db.rollback()
        logger.info("seed_api_key_skipped: key already exists")
