from pathlib import Path

from app.core.config import settings
from app.core.exceptions import AppError
from app.core.security import hash_password, verify_password
from app.models.user import User

_EXT_BY_MIME = {
    "image/jpeg": "jpg",
    "image/png": "png",
    "image/webp": "webp",
}


def avatar_dir() -> Path:
    """Return avatar storage directory, creating it when needed"""
    path = Path(settings.avatar_dir)
    path.mkdir(parents=True, exist_ok=True)
    return path


def avatar_path_for(user_id: str) -> Path | None:
    """Return existing avatar file path for user id, if present"""
    root = avatar_dir()
    for ext in _EXT_BY_MIME.values():
        candidate = root / f"{user_id}.{ext}"
        if candidate.is_file():
            return candidate
    return None


def avatar_url_for(user: User) -> str | None:
    """Return API URL for avatar when file exists, otherwise None"""
    return "/api/v1/me/avatar" if avatar_path_for(str(user.id)) else None


def change_password(user: User, current_password: str, new_password: str) -> None:
    """Update user password hash after credential and reuse checks"""
    if not user.password_hash or not verify_password(current_password, user.password_hash):
        raise AppError("INVALID_CREDENTIALS", "Invalid current password.", 401)
    if verify_password(new_password, user.password_hash):
        raise AppError("PASSWORD_REUSE", "New password must be different from current.", 400)
    user.password_hash = hash_password(new_password)


def validate_avatar_upload(content_type: str | None, size_bytes: int) -> str:
    """Validate avatar MIME/size and return normalized file extension"""
    mime = (content_type or "").lower().strip()
    if mime not in _EXT_BY_MIME:
        raise AppError("UNSUPPORTED_MEDIA_TYPE", "Only JPEG, PNG and WEBP are allowed.", 415)
    if size_bytes > settings.avatar_max_bytes:
        raise AppError(
            "PAYLOAD_TOO_LARGE",
            f"Avatar file is too large. Max size: {settings.avatar_max_bytes} bytes.",
            413,
        )
    return _EXT_BY_MIME[mime]


def save_avatar(user: User, raw: bytes, ext: str) -> None:
    """Replace existing avatar files and save a new avatar payload"""
    root = avatar_dir()
    base_name = str(user.id)
    for old_ext in _EXT_BY_MIME.values():
        old_file = root / f"{base_name}.{old_ext}"
        if old_file.is_file():
            old_file.unlink()
    target = root / f"{base_name}.{ext}"
    target.write_bytes(raw)


def delete_avatar(user: User) -> bool:
    """Delete avatar file for user; return True when a file was removed"""
    path = avatar_path_for(str(user.id))
    if path is None:
        return False
    path.unlink()
    return True
