from datetime import datetime, timezone

from app.core.exceptions import AppError


def ensure_user_not_banned(is_active: bool, ban_until: datetime | None) -> bool:
    now = datetime.now(timezone.utc)

    if ban_until is not None:
        if ban_until > now:
            raise AppError("USER_BANNED", "User is temporarily banned.", 403)
        return True

    if not is_active:
        raise AppError("USER_NOT_FOUND", "User not found.", 401)

    return False
