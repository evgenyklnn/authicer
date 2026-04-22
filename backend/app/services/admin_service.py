from sqlalchemy.orm import Session
from app.models.user import User, UserRole
from app.core.exceptions import AppError
from app.core.security import get_id_from_token, hash_password
from app.core.config import settings
from app.services.notify_service import notify, IncidentType, NotificationType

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
    print(user.role, user.email)
    return user is not None and user.role == UserRole.admin

def admin_ban_user(db: Session, authorization: str, target_user_id: str, reason: str, message: str) -> None:
    if(not is_admin(db, authorization=authorization)):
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
    target_user.is_active = False
    notify(db=db, message="Ты забанен!", user_id=target_user_id, incident_type=IncidentType.ACCOUNT_LOCKOUT, notify_type=NotificationType.ADMIN, details={"msg": "Reason: " + reason + ". " + message})
    db.commit()

def admin_get_users(db: Session, authorization: str) -> list[User]:
    if(not is_admin(db, authorization=authorization)):
        raise AppError(
            "USER_NOT_FOUND",
            "User not found",
            401,
        )
    return db.query(User).all()