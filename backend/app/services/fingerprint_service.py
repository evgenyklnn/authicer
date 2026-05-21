import hashlib
from uuid import UUID

from sqlalchemy.orm import Session

from app.api.device_auth import DeviceClientAuth
from app.core.exceptions import AppError
from app.core.security import create_access_token
from app.core.user_access import ensure_user_not_banned
from app.models.device import Device, DeviceStatus
from app.models.key import ApiKey
from app.models.user import User
from app.schemas.fingerprint import DeviceOut
from app.services.ip_service import get_ip_address, save_user_ip
from app.services.keys_service import update_key_last_used
from app.services.notify_service import IncidentType, NotificationType, notify
from datetime import datetime, timezone


def _mark_user_logged_in(db: Session, user: User) -> None:
    user.last_login_at = datetime.now(timezone.utc)
    db.add(user)
    db.commit()
    db.refresh(user)


def _issue_device_login_token(db: Session, user: User, ip: str, api_key_id: UUID) -> str:
    should_reset_ban = ensure_user_not_banned(user.is_active, user.ban_until)
    if should_reset_ban:
        user.is_active = True
        user.ban_until = None
        db.commit()
    ip_address = get_ip_address(db, user.id)
    if ip_address and ip_address != ip:
        notify(
            db,
            "Login from new IP address",
            NotificationType.WARNING,
            user.id,
            IncidentType.ACCOUNT_LOCKOUT,
            {"old_ip": ip_address, "new_ip": ip},
        )
    save_user_ip(db=db, user_id=user.id, ip=ip)
    _mark_user_logged_in(db, user)
    update_key_last_used(db, key_id=api_key_id)
    return create_access_token(user.id, user.email, user.role)


def fingerprint_check_device_status(
    db: Session,
    email: str,
    fingerprint: str,
    ip: str,
    client: DeviceClientAuth,
) -> tuple[str, str, str | None]:
    fingerprint_hash = hashlib.sha256(fingerprint.encode("utf-8")).digest()
    email_norm = str(email).lower().strip()
    query = (
        db.query(Device)
        .filter(
            Device.fingerprint_hash == fingerprint_hash,
            Device.status == DeviceStatus.ACTIVE,
        )
    )
    
    if client.kind == "user":
        if client.api_key is None:
            raise AppError("SERVER_ERROR", "Invalid API key context.", 500)
        query = query.filter(Device.api_key_id == client.api_key.id)
    device = query.first()
    if not device:
        raise AppError("DEVICE_NOT_FOUND", "Device not registered query.filter(Device.api_key_id == client.api_key.id)", 404)
    
    if client.kind != "user":
        user = db.query(User).filter(User.id == device.user_id).first()
        if not user:
            raise AppError("USER_NOT_FOUND", "User not found", 401)
        
        token = _issue_device_login_token(db, user, ip, device.api_key_id)
        return ("200", str(device.id), token)
    return ("200", str(device.user_id), "-")


def fingerprint_register_device(
    db: Session,
    user_id: UUID,
    app_id: str,
    fingerprint: str,
    key_id: UUID,
    client: DeviceClientAuth,
) -> tuple[str, str]:
    del app_id  # reserved for future app scoping
    print("registering device for user_id", user_id, "with key_id", key_id, "client kind", client.kind)
    if client.kind == "spa":
        row = (
            db.query(ApiKey)
            .filter(
                ApiKey.id == key_id,
                ApiKey.revoked_at.is_(None),
            )
            .first()
        )
        if not row:
            raise AppError("KEY_NOT_FOUND", f"API key not found for this user {client.kind} {key_id} {user_id}.", 404)
        api_key_ref = row
    else:
        if client.api_key is None:
            raise AppError("SERVER_ERROR", "Invalid client state.", 500)
        print("client api key", client.api_key.id, "client api key user id", client.api_key.user_id)
        # if client.api_key.id != key_id:
        # if client.api_key.user_id != user_id:
        #     print("mismatch")
            # raise AppError("KEY_MISMATCH", "Request key_id does not match API key header.", 400)
        api_key_ref = client.api_key

    fingerprint_hash = hashlib.sha256(fingerprint.encode("utf-8")).digest()
    existing_device = (
        db.query(Device)
        .filter(
            Device.user_id == user_id,
            Device.fingerprint_hash == fingerprint_hash,
            Device.api_key_id == client.api_key.id,
        )
        .first()
    )
    if existing_device:
        raise AppError(
            "USER_ALREADY_EXISTS",
            "Fingerprint already registered",
            409,
        )

    device = Device(
        user_id=user_id,
        api_key_id=api_key_ref.id,
        fingerprint_hash=fingerprint_hash,
        status=DeviceStatus.ACTIVE,
        pending_expires_at=None,
    )
    db.add(device)
    db.commit()
    db.refresh(device)
    update_key_last_used(db, key_id=api_key_ref.id)
    return ("200", str(device.id))


def fingerprint_get_devices(db: Session, user: User):
    try:
        devices_db = db.query(Device).filter(Device.user_id == user.id).all()
        devices_out = []
        for device in devices_db:
            device_out = DeviceOut(
                id=device.id,
                user_id=device.user_id,
                api_key_id=device.api_key_id,
                fingerprint_hash=device.fingerprint_hash.hex(),
                status=device.status,
                pending_expires_at=device.pending_expires_at,
                created_at=device.created_at,
                last_used=device.last_used,
            )
            devices_out.append(device_out)

        return "200", devices_out
    except Exception:
        raise AppError(
            "SERVER_ERROR",
            "Server error",
            500,
        )


def assert_device_api_access(user: User, client: DeviceClientAuth) -> None:
    if client.kind == "user":
        if client.api_key is None or client.api_key.user_id != user.id:
            raise AppError("FORBIDDEN", "API key does not belong to the current user.", 403)


def fingerprint_service_delete_device(db: Session, device_id: UUID, user: User):
    device = db.query(Device).filter(Device.id == device_id).first()
    if not device:
        raise AppError(
            "DEVICE_NOT_FOUND",
            "Device not found",
            404,
        )

    if device.user_id != user.id:
        notify(
            db,
            "Attempt to delete another user's device",
            NotificationType.WARNING,
            device.user_id,
            IncidentType.FOREIGN_DEVICE_DELETE_ATTEMPT,
            {"attempted_by_user_id": str(user.id), "device_id": str(device.id)},
        )
        raise AppError(
            "FORBIDDEN",
            "You do not own this device",
            403,
        )

    db.delete(device)
    db.commit()
    return "200", "Device deleted successfully"
