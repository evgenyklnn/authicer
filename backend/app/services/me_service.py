from pathlib import Path
from datetime import datetime, timezone
from uuid import UUID, uuid4

from app.core.config import settings
from app.core.exceptions import AppError
from app.core.http.uploads import validate_upload_constraints
from app.core.security import hash_password, verify_password
from app.models.user import User
from app.schemas.me import DocumentOut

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
    mime = validate_upload_constraints(
        content_type=content_type,
        size_bytes=size_bytes,
        max_bytes=settings.avatar_max_bytes,
        allowed_mime=set(_EXT_BY_MIME.keys()),
        unsupported_message="Only JPEG, PNG and WEBP are allowed.",
        too_large_message="Avatar file is too large.",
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


def documents_dir() -> Path:
    """Return documents root storage directory, creating it when needed."""
    path = Path(settings.documents_dir)
    path.mkdir(parents=True, exist_ok=True)
    return path


def user_documents_dir(user: User) -> Path:
    """Per-user documents directory."""
    path = documents_dir() / str(user.id)
    path.mkdir(parents=True, exist_ok=True)
    return path


def _sanitize_document_name(name: str | None) -> str:
    base = Path(name or "").name.strip().replace("\\", "_").replace("/", "_")
    if not base:
        base = "document.bin"
    return base


def create_document_target(user: User, original_name: str | None) -> tuple[str, str, Path]:
    """Create document id/name/path tuple for an incoming upload."""
    doc_id = str(uuid4())
    safe_name = _sanitize_document_name(original_name)
    target = user_documents_dir(user) / f"{doc_id}__{safe_name}"
    return doc_id, safe_name, target


def document_out_from_path(document_id: str, display_name: str, path: Path) -> DocumentOut:
    stat = path.stat()
    created = datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc)
    return DocumentOut(id=document_id, name=display_name, size_bytes=stat.st_size, created_at=created)


def save_document(user: User, raw: bytes, original_name: str | None) -> DocumentOut:
    """
    Save user document as-is (no MIME/extension restrictions, no size limit).
    """
    doc_id, safe_name, target = create_document_target(user, original_name)
    target.write_bytes(raw)
    return document_out_from_path(doc_id, safe_name, target)


def list_documents(user: User) -> list[DocumentOut]:
    out: list[DocumentOut] = []
    root = user_documents_dir(user)
    for item in root.iterdir():
        if not item.is_file():
            continue
        name = item.name
        if "__" not in name:
            # Ignore unknown files.
            continue
        doc_id, display_name = name.split("__", 1)
        try:
            UUID(doc_id)
        except ValueError:
            continue
        stat = item.stat()
        out.append(
            DocumentOut(
                id=doc_id,
                name=display_name,
                size_bytes=stat.st_size,
                created_at=datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc),
            )
        )
    out.sort(key=lambda d: d.created_at, reverse=True)
    return out


def get_document_path(user: User, document_id: str) -> Path | None:
    root = user_documents_dir(user)
    prefix = f"{document_id}__"
    for item in root.iterdir():
        if item.is_file() and item.name.startswith(prefix):
            return item
    return None


def delete_document(user: User, document_id: str) -> bool:
    path = get_document_path(user, document_id)
    if path is None:
        return False
    path.unlink()
    return True
