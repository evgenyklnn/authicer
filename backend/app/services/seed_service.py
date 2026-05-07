import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import hash_password
from app.models.user import User, UserRole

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
