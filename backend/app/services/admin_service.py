from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.core.security import get_id_from_token
from app.core.user_access import ensure_user_not_banned
from app.models.user import User, UserRole
from app.services.notify_service import IncidentType, NotificationType, notify


def is_admin(db: Session, authorization: str) -> bool:
    if not authorization.startswith("Bearer "):
        raise AppError(
            "INVALID_AUTH",
            "Invalid authorization header",
            401,
        )

    access_token = authorization[7:]
    user_id = get_id_from_token(access_token)
    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        return False
    should_reset_ban = ensure_user_not_banned(user.is_active, user.ban_until)
    if should_reset_ban:
        user.is_active = True
        user.ban_until = None
        db.commit()
    return user is not None and user.role == UserRole.admin


def admin_ban_user(
    db: Session,
    authorization: str,
    target_user_id: str,
    reason: str,
    message: str,
    time_ban: int,
    is_ban: bool,
) -> None:
    if not is_admin(db, authorization=authorization):
        raise AppError(
            "USER_NOT_FOUND",
            "User not found",
            401,
        )

    target_user = db.query(User).filter(User.id == target_user_id).first()
    if not target_user:
        raise AppError(
            "TARGET_USER_NOT_FOUND",
            "Target user not found",
            404,
        )

    if is_ban:
        if time_ban <= 0:
            raise AppError(
                "INVALID_BAN_TIME",
                "Ban time must be greater than 0.",
                400,
            )
        if not target_user.is_active:
            raise AppError(
                "USER_ALREADY_BANNED",
                "User is already banned",
                409,
            )

        target_user.is_active = False
        target_user.ban_until = datetime.now(timezone.utc) + timedelta(minutes=time_ban)
        notify_message = f"Your account has been banned for {time_ban} minute(s)."
        action = "banned"
    else:
        if target_user.is_active:
            raise AppError(
                "USER_ALREADY_ACTIVE",
                "User is already active",
                409,
            )

        target_user.is_active = True
        target_user.ban_until = None
        notify_message = "Your account has been unbanned."
        action = "unbanned"

    notify(
        db=db,
        message=notify_message,
        user_id=target_user_id,
        incident_type=IncidentType.ACCOUNT_LOCKOUT,
        notify_type=NotificationType.WARNING,
        details={
            "action": action,
            "reason": reason,
            "message": message,
            "time_ban_minutes": time_ban,
        },
    )
    db.commit()


def admin_change_right_user(db: Session, authorization: str, target_user_id: str, reason: str, message: str) -> None:
    if not is_admin(db, authorization=authorization):
        raise AppError(
            "USER_NOT_FOUND",
            "User not found",
            401,
        )

    target_user = db.query(User).filter(User.id == target_user_id).first()
    if not target_user:
        raise AppError(
            "TARGET_USER_NOT_FOUND",
            "Target user not found",
            404,
        )

    target_user.role = UserRole.user if target_user.role == UserRole.admin else UserRole.admin
    notify(
        db=db,
        message="Your account role has been changed.",
        user_id=target_user_id,
        incident_type=IncidentType.ACCOUNT_LOCKOUT,
        notify_type=NotificationType.ADMIN,
        details={"reason": reason, "message": message, "new_role": target_user.role.value},
    )
    db.commit()


def admin_get_users(db: Session, authorization: str) -> list[User]:
    if not is_admin(db, authorization=authorization):
        raise AppError(
            "USER_NOT_FOUND",
            "User not found",
            401,
        )
    return db.query(User).all()
