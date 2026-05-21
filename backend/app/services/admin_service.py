from datetime import datetime, timedelta, timezone
from uuid import UUID

from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.core.config import settings
from app.models.incident import IncidentRecord
from app.models.session import UserSession
from app.models.user import User, UserRole
from app.schemas.admin import AdminIncidentOut, AdminIpLocationOut, UserOut
from app.services.ip_service import ensure_ip_coordinates, get_all_ip_records
from app.services.notify_service import IncidentType, NotificationType, get_incidents, notify
from app.models.key import ApiKey
from app.schemas.admin import AdminApiKeyOut

def admin_ban_user(
    db: Session,
    target_user_id: str,
    reason: str,
    message: str,
    time_ban: int,
    is_ban: bool,
) -> None:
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
        now = datetime.now(timezone.utc)
        active_sessions = db.scalars(
            select(UserSession).where(
                and_(
                    UserSession.user_id == target_user.id,
                    UserSession.revoked_at.is_(None),
                    UserSession.expires_at > now,
                )
            )
        ).all()
        for sess in active_sessions:
            sess.revoked_at = now
            db.add(sess)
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


def admin_change_right_user(db: Session, target_user_id: str, reason: str, message: str) -> None:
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


def admin_delete_user(db: Session, target_user_id: str) -> None:
    target_user = db.query(User).filter(User.id == target_user_id).first()
    if not target_user:
        raise AppError(
            "TARGET_USER_NOT_FOUND",
            "Target user not found",
            404,
        )
    db.delete(target_user)
    db.commit()


def admin_get_users(db: Session) -> list[UserOut]:
    users = db.query(User).all()
    now = datetime.now(timezone.utc)
    sessions_count_rows = db.execute(
        select(UserSession.user_id, func.count(UserSession.id))
        .where(
            and_(
                UserSession.revoked_at.is_(None),
                UserSession.expires_at > now,
            )
        )
        .group_by(UserSession.user_id)
    ).all()
    sessions_count_by_user = {user_id: int(count) for user_id, count in sessions_count_rows}
    return [
        UserOut(
            id=user.id,
            email=user.email,
            role=user.role,
            created_at=user.created_at,
            last_login_at=user.last_login_at,
            is_active=user.is_active,
            two_factor_enabled=user.two_factor_enabled,
            has_active_session=sessions_count_by_user.get(user.id, 0) > 0,
            active_sessions_count=sessions_count_by_user.get(user.id, 0),
        )
        for user in users
    ]


def admin_revoke_user_sessions(db: Session, *, target_user_id: str) -> int:
    target_user = db.query(User).filter(User.id == target_user_id).first()
    if not target_user:
        raise AppError(
            "TARGET_USER_NOT_FOUND",
            "Target user not found",
            404,
        )

    now = datetime.now(timezone.utc)
    active_sessions = db.scalars(
        select(UserSession).where(
            and_(
                UserSession.user_id == target_user.id,
                UserSession.revoked_at.is_(None),
                UserSession.expires_at > now,
            )
        )
    ).all()
    revoked_count = 0
    for sess in active_sessions:
        sess.revoked_at = now
        db.add(sess)
        revoked_count += 1
    db.commit()
    return revoked_count


def admin_get_ip_locations(db: Session) -> list[AdminIpLocationOut]:
    users_by_id = {user.id: user for user in db.query(User).all()}
    locations: list[AdminIpLocationOut] = []


    for ip_record in get_all_ip_records(db):
        user = users_by_id.get(ip_record.user_id)

        if user is None:
            print(f"User not found for IP record {ip_record.id}, user_id: {ip_record.user_id}")
            continue
        enriched = ensure_ip_coordinates(db, ip_record)
        print(f"Enriched IP location for user {user.id}: {enriched.ip}")
        locations.append(
            AdminIpLocationOut(
                id=enriched.id,
                user_id=user.id,
                email=user.email,
                role=user.role,
                is_active=user.is_active,
                last_login_at=user.last_login_at,
                ip=enriched.ip,
                country=enriched.country,
                latitude=enriched.latitude,
                longitude=enriched.longitude,
            )
        )
    else:
        print("No IP records found in the database.")

    return locations

def admin_get_incidents(
    db: Session,
    *,
    user_id: str | None = None,
    incident_type: str | None = None,
    notification_type: str | None = None,
    limit: int = 100,
) -> list[AdminIncidentOut]:
    parsed_user_id: UUID | None = None
    if user_id:
        try:
            parsed_user_id = UUID(user_id)
        except ValueError as e:
            raise AppError("INVALID_USER_ID", "Invalid user id.", 400) from e

    incidents: list[IncidentRecord] = get_incidents(
        db,
        user_id=parsed_user_id,
        incident_type=incident_type,
        notification_type=notification_type,
        limit=max(1, min(limit, 500)),
    )
    users_by_id = {user.id: user for user in db.query(User).all()}
    return [
        AdminIncidentOut(
            id=incident.id,
            user_id=incident.user_id,
            email=users_by_id.get(incident.user_id).email if users_by_id.get(incident.user_id) else "Unknown user",
            incident_type=incident.incident_type,
            weight=incident.weight,
            timestamp=incident.timestamp,
            notification_type=incident.notification_type.value,
            message=incident.message,
            details=incident.details,
        )
        for incident in incidents
    ]

def admin_get_api_keys(db: Session) -> list[AdminApiKeyOut]:
    results = (
        db.query(ApiKey, User.email)
        .join(User, ApiKey.user_id == User.id)
        .filter(ApiKey.id != settings.spa_client_api_key_id)
        .order_by(ApiKey.created_at.desc())
        .all()
    )
    
    return [
        AdminApiKeyOut(
            id=str(key.id),
            name=key.name,
            key=key.name[:4] + "****" + key.name[-4:],
            created_at=key.created_at.isoformat() if key.created_at else None,
            last_used_at=key.last_used_at.isoformat() if key.last_used_at else None,
            is_active=(key.revoked_at is None),
            email=email,
        )
        for key, email in results
    ]

def admin_delete_api_key(db: Session, key_id: str) -> None:
    try:
        key_uuid = UUID(key_id)
    except ValueError as e:
        raise AppError("INVALID_KEY_ID", "Invalid API key ID format.", 400) from e

    api_key = db.query(ApiKey).filter(ApiKey.id == key_uuid).first()
    if not api_key:
        raise AppError("API_KEY_NOT_FOUND", "API key not found.", 404)

    db.delete(api_key)
    db.commit()