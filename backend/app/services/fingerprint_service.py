import hashlib
from uuid import UUID
from sqlalchemy.orm import Session
from app.models.device import Device, DeviceStatus
from app.schemas.fingerprint import DeviceOut
from app.models.user import User
from app.models.key import ApiKey
from app.models.challenge import Challenge
from app.core.exceptions import AppError
from app.core.user_access import ensure_user_not_banned
from datetime import timedelta, datetime, timezone
from app.core.security import generate_challenge, create_access_token, verify_signature, get_id_from_token
from app.services.ip_service import get_ip_address, save_user_ip
from app.services.keys_service import update_key_last_used
from app.services.notify_service import IncidentType, NotificationType, notify
from app.models.device import Device

MAX_TIME_ALIVE = timedelta(days=1)


def _mark_user_logged_in(db: Session, user: User) -> None:
    user.last_login_at = datetime.now(timezone.utc)
    db.add(user)
    db.commit()
    db.refresh(user)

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

def _add_challenge_db(db: Session, challenge_bytes: bytes, device_id: UUID, ttl_minutes: int = 5) -> bool:
    try:
        expires_at = datetime.now(timezone.utc) + timedelta(minutes=ttl_minutes)
        challenge_record = Challenge(
            device_id=device_id,
            challenge=challenge_bytes, 
            expires_at=expires_at,
            used=False
        )
        db.add(challenge_record)
        db.flush()
        return True
    except Exception:
        return False

def fingerprint_check_device_status(
    db: Session,
    email: str,
    fingerprint: str,
    ip: str,
    api_key_id: UUID | None = None,
) -> tuple[str, str, str | None, str | None]:
    fingerprint_hash = hashlib.sha256(fingerprint.encode('utf-8')).digest()
    email_norm = str(email).lower().strip()
    query = (
        db.query(Device)
        .join(User, Device.user_id == User.id)
        .filter(
            Device.fingerprint_hash == fingerprint_hash,
            User.email == email_norm,
        )
    )
    if api_key_id is not None:
        query = query.filter(Device.api_key_id == api_key_id)
    device = query.first()
    if not device:
        raise AppError("DEVICE_NOT_FOUND", "Device not registered", 404)

    need_challenge = False
    if device.status != DeviceStatus.ACTIVE:
        need_challenge = True
    elif device.last_used and (datetime.now(timezone.utc) - device.last_used) > MAX_TIME_ALIVE:
        need_challenge = True

    if need_challenge:
        if device.status == DeviceStatus.ACTIVE:
            device.status = DeviceStatus.PENDING
            device.pending_expires_at = datetime.utcnow() + timedelta(minutes=5)
        challenge_byte, challenge_b64 = generate_challenge()
        if not _add_challenge_db(db, challenge_byte, device.id):
            raise AppError("SERVER_ERROR", "Failed to create challenge", 500)
        db.commit()
        return ("202", str(device.id), None, challenge_b64)
    else:
        user = db.query(User).filter(
            User.id == device.user_id,
        ).first()
        if not user:
            raise AppError(
                "USER_NOT_FOUND",
                "API key not found",
                401,
            )
        should_reset_ban = ensure_user_not_banned(user.is_active, user.ban_until)
        if should_reset_ban:
            user.is_active = True
            user.ban_until = None
            db.commit()
        ip_address = get_ip_address(db, user.id)
        if ip_address and ip_address != ip:
            notify(db, "Login from new IP address", NotificationType.WARNING, user.id, IncidentType.ACCOUNT_LOCKOUT, {"old_ip": ip_address, "new_ip": ip})
        save_user_ip(db=db, user_id=user.id, ip=ip)
        _mark_user_logged_in(db, user)
        token = create_access_token(user.id, user.email, user.role)
        return ("200", str(device.id), token, None)

def fingerprint_verify_sign(
    db: Session,
    device_id: str,
    sign: str,
    ip: str,
    api_key_id: UUID | None = None,
) -> tuple[str, str]:
    device = db.query(Device).filter(
        Device.id == device_id,
    ).first()
    if not device or (api_key_id is not None and device.api_key_id != api_key_id):
        raise AppError(
            "DEVICE_NOT_FOUND",
            "API key not found",
            401,
        )

    if device.status != DeviceStatus.PENDING:
        raise AppError(
            "INVALID_STATE", 
            "Device is not in pending state", 
            400
        )
    # need fix
    # if device.pending_expires_at and device.pending_expires_at < datetime.now(timezone.utc):    
    #     raise AppError(
    #         "PENDING_EXPIRED", 
    #         "Pending period expired, please re-register", 
    #         400
    #     )

    challenge_record = db.query(Challenge).filter(
        Challenge.device_id == device.id,
        Challenge.used == False
    ).first()
    if not challenge_record:
        raise AppError(
            "CHALLENGE_NOT_FOUND", 
            "No valid challenge found for this device", 
            400
        )
   
    user = db.query(User).filter(
        User.id == device.user_id,
    ).first()
    if not user:
        raise AppError(
            "USER_NOT_FOUND",
            "API key not found",
            401,
        )
    should_reset_ban = ensure_user_not_banned(user.is_active, user.ban_until)
    if should_reset_ban:
        user.is_active = True
        user.ban_until = None
        db.commit()

    api_key = db.query(ApiKey).filter(
        ApiKey.id == device.api_key_id,
        ApiKey.user_id == user.id,
        ApiKey.revoked_at.is_(None)
    ).first()

    message = challenge_record.challenge 
    signature_b64 = sign
    
    if not verify_signature(api_key.public_key, message, signature_b64):
        notify(db, "Failed fingerprint verification", NotificationType.WARNING, user.id, IncidentType.FINGERPRINT_VERIFICATION_FAILURE, {"msg": "Somebody tried to use a invalid fingerprint", "device_id": str(device.id)})
        raise AppError(
            "INVALID_SIGNATURE", 
            "Signature verification failed", 
            401
        )

    device.status = DeviceStatus.ACTIVE
    device.pending_expires_at = None
    challenge_record.used = True
    db.commit()

    update_key_last_used(db, key_id=api_key.id)
    ip_address = get_ip_address(db, user.id)
    if ip_address and ip_address != ip:
        notify(db, "Login from new IP address", NotificationType.WARNING, user.id, IncidentType.ACCOUNT_LOCKOUT, {"old_ip": ip_address, "new_ip": ip})
    save_user_ip(db=db, user_id=user.id, ip=ip)
    _mark_user_logged_in(db, user)
    
    token = create_access_token(user.id, user.email, user.role)
    return "200", token

def fingerprint_register_device(db: Session, user_id: str, app_id: str, fingerprint: str, key_id: str) -> tuple[str, str, str]:
    try:
        user_id = UUID(user_id)
        key_id = UUID(key_id)
    except ValueError:
        raise AppError("INVALID_ID", "Invalid user_id or key_id format", 400)
    
    api_key = db.query(ApiKey).filter(
        ApiKey.id == key_id,
        ApiKey.user_id == user_id,
        ApiKey.revoked_at.is_(None)
    ).first()
    if not api_key:
        raise AppError(
            "USER_NOT_FOUND",
            "API key not found",
            404,
        )
    fingerprint_hash = hashlib.sha256(fingerprint.encode('utf-8')).digest()
    existing_device = db.query(Device).filter(
        Device.user_id == user_id,
        Device.fingerprint_hash == fingerprint_hash
    ).first()
    if existing_device:
        raise AppError(
            "USER_ALREADY_EXISTS",
            "Fingerprint already registered",
            409,
        )

    device = Device(
        user_id=user_id,
        api_key_id=api_key.id,
        fingerprint_hash=fingerprint_hash,
        status=DeviceStatus.PENDING,
        pending_expires_at=datetime.utcnow() + timedelta(minutes=5)
    )
    db.add(device)
    db.flush()

    challenge_byte, challenge_b64 = generate_challenge()
    challenge = Challenge(
        device_id=device.id,
        challenge=challenge_byte,
        expires_at=datetime.utcnow() + timedelta(minutes=5),
        used=False
    )
    db.add(challenge)
    db.commit()

    return (
        "200",
        device.id,
        challenge_b64
    )

def fingerprint_get_devices(db: Session, authorization: str):
    user = _get_authenticated_user(db, authorization)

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
    except:
        raise AppError(
            "SERVER_ERROR",
            "Server error",
            500,
        )

def fingerprint_service_delete_device(db: Session, device_id: UUID, authorization: str):
    user = _get_authenticated_user(db, authorization)
    
    device = db.query(Device).filter(Device.id == device_id).first()
    if not device:
        raise AppError(
            "DEVICE_NOT_FOUND",
            "Device not found",
            404,
        )
    
    if device.user_id != user.id:
        notify(db, "Attempt to delete another user's device",NotificationType.WARNING, device.user_id, IncidentType.FOREIGN_DEVICE_DELETE_ATTEMPT, {"attempted_by_user_id": str(user.id), "device_id": str(device.id)},)
        raise AppError(
            "FORBIDDEN",
            "You do not own this device",
            403,
        )

    challenge = db.query(Challenge).filter(Challenge.device_id == device.id).first()
    db.delete(challenge)
    db.delete(device)
    db.commit()
    return "200", "Device deleted successfully"
    
