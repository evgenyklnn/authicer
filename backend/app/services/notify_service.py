from uuid import UUID
import logging
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.core.exceptions import AppError
from app.models.incident import IncidentRecord, TypeOfNotification
from app.models.user import User
from enum import Enum
from app.core.notify import send_email

logger = logging.getLogger(__name__)

class IncidentType(str, Enum):
    DIFFERENT_IP = "different_ip"
    INVALID_PASSWORD = "invalid_password"
    REPEATED_FAILED_ATTEMPT = "repeated_failed_attempt"
    EXCESSIVE_LOGIN_ATTEMPTS = "excessive_login_attempts"
    SUSPICIOUS_USER_AGENT = "suspicious_user_agent"
    TWO_FA_FAILURE = "two_fa_failure"
    ACCOUNT_LOCKOUT = "account_lockout"
    ACCOUNT_REGISTER = "account_register"
    FINGERPRINT_VERIFICATION_FAILURE = "fingerprint_verification_failure"
    FOREIGN_DEVICE_DELETE_ATTEMPT = "foreign_device_delete_attempt"

INCIDENT_DESCRIPTIONS = {
    IncidentType.DIFFERENT_IP: "Вход с другого IP-адреса",
    IncidentType.INVALID_PASSWORD: "Попытка входа с неверным паролем",
    IncidentType.REPEATED_FAILED_ATTEMPT: "Неудачная попытка повторить действие",
    IncidentType.EXCESSIVE_LOGIN_ATTEMPTS: "Слишком много попыток входа за короткое время",
    IncidentType.SUSPICIOUS_USER_AGENT: "Подозрительный User-Agent (браузер/устройство)",
    IncidentType.TWO_FA_FAILURE: "Неудачная попытка двухфакторной аутентификации",
    IncidentType.ACCOUNT_LOCKOUT: "Блокировка аккаунта из-за нарушений",
    IncidentType.ACCOUNT_REGISTER: "Регистрация нового аккаунта",
    IncidentType.FINGERPRINT_VERIFICATION_FAILURE: "Неудачная попытка подтверждения подписи",
    IncidentType.FOREIGN_DEVICE_DELETE_ATTEMPT: "Попытка удалить чужое устройство",
}

INCIDENT_WEIGHTS = {
    IncidentType.DIFFERENT_IP: 200,
    IncidentType.INVALID_PASSWORD: 100,
    IncidentType.REPEATED_FAILED_ATTEMPT: 150,
    IncidentType.EXCESSIVE_LOGIN_ATTEMPTS: 300,
    IncidentType.SUSPICIOUS_USER_AGENT: 120,
    IncidentType.TWO_FA_FAILURE: 180,
    IncidentType.ACCOUNT_LOCKOUT: 500,
    IncidentType.FINGERPRINT_VERIFICATION_FAILURE: 200,
    IncidentType.FOREIGN_DEVICE_DELETE_ATTEMPT: 250,
}

class NotificationType(str, Enum):
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"
    ADMIN = "admin"

def admin_emails(db:Session) -> list[str]:
    # Placeholder implementation - replace with actual admin email retrieval logic
    # return ["max.za4@yandex.ru", "kalinin.zhe@yandex.ru", "gumunus@yandex.ru"]
    return ["gumunus@yandex.ru"]

def _add_incident_db(db: Session, message: str, notify_type: NotificationType, user_id: UUID, incident_type: IncidentType, details: dict) -> str:
    """Creates an incident record in the database and returns status and risk_id."""
    try:
        weight = INCIDENT_WEIGHTS.get(incident_type, 100)
        incident = IncidentRecord(
            user_id=user_id,
            incident_type=incident_type.value,
            weight=weight,
            notification_type=notify_type,
            message=message,
            details=details,
        )
        db.add(incident)
        db.commit()
        return str(incident.id)
    except Exception as e:
        logger.exception("incident_create_failed")
        return None

def notify(db: Session, message: str, notify_type: NotificationType, user_id: UUID, incident_type: IncidentType, details: dict) -> tuple[str, str]:
    """Sends a notification about an incident and returns status and risk_id."""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise AppError(
            "USER_NOT_FOUND",
            "User not found",
            401,
        )
    
    risk_id = _add_incident_db(db, message, notify_type, user_id, incident_type, details)
    if (risk_id is None):
        raise AppError(
            "SERVER_ERROR",
            "Fail create incident record",
            500,
        )

    human_incident = INCIDENT_DESCRIPTIONS.get(incident_type, message or incident_type.value)
    email_body = f"Incident: {human_incident}\nDetails: {details}"
    
    if (notify_type in (NotificationType.WARNING, NotificationType.CRITICAL)):
        if (not send_email(to_email=user.email, subject=f"Security Alert: {notify_type.value}", body=email_body)):
            logger.warning("email_send_failed user=%s type=%s", user.email, notify_type.value)
    if notify_type == NotificationType.ADMIN:
        for email in admin_emails(db):
            if not send_email(to_email=email, subject=f"Admin Notification: {notify_type.value}", body=email_body):
                logger.warning("admin_email_send_failed to=%s type=%s", email, notify_type.value)
    return "200", risk_id


def get_incidents(
    db: Session,
    *,
    user_id: UUID | None = None,
    incident_type: str | None = None,
    notification_type: str | None = None,
    limit: int = 100,
) -> list[IncidentRecord]:
    stmt = select(IncidentRecord).order_by(IncidentRecord.timestamp.desc()).limit(limit)
    if user_id is not None:
        stmt = stmt.where(IncidentRecord.user_id == user_id)
    if incident_type:
        stmt = stmt.where(IncidentRecord.incident_type == incident_type)
    if notification_type:
        stmt = stmt.where(IncidentRecord.notification_type == TypeOfNotification(notification_type))
    return list(db.scalars(stmt).all())

