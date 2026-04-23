from fastapi import APIRouter, File, UploadFile
from fastapi.responses import FileResponse

from app.api.deps import CurrentUser, DbSession
from app.core.exceptions import AppError
from app.schemas.me import ChangePasswordRequest, MeResponse
from app.services.me_service import (
    avatar_path_for,
    avatar_url_for,
    change_password,
    delete_avatar,
    save_avatar,
    validate_avatar_upload,
)

router = APIRouter()


@router.get("/me", response_model=MeResponse)
def get_me(user: CurrentUser) -> MeResponse:
    """Return profile/settings snapshot for current authenticated user."""
    return MeResponse(
        id=user.id,
        email=user.email,
        role=user.role.value,
        is_active=user.is_active,
        two_factor_enabled=user.two_factor_enabled,
        avatar_url=avatar_url_for(user),
    )


@router.post("/me/password", status_code=204)
def update_password(body: ChangePasswordRequest, db: DbSession, user: CurrentUser) -> None:
    """Change password for current user after validating current password."""
    change_password(user, body.current_password, body.new_password)
    db.add(user)
    db.commit()
    return None


@router.post("/me/avatar", status_code=204)
async def upload_avatar(db: DbSession, user: CurrentUser, file: UploadFile = File(...)) -> None:
    """Upload and replace current user avatar (JPEG/PNG/WEBP)."""
    raw = await file.read()
    ext = validate_avatar_upload(file.content_type, len(raw))
    save_avatar(user, raw, ext)
    db.add(user)
    db.commit()
    return None


@router.get("/me/avatar")
def get_avatar(user: CurrentUser) -> FileResponse:
    """Return avatar file for current authenticated user."""
    path = avatar_path_for(str(user.id))
    if path is None:
        raise AppError("AVATAR_NOT_FOUND", "Avatar not found.", 404)
    return FileResponse(path=path)


@router.delete("/me/avatar", status_code=204)
def remove_avatar(user: CurrentUser) -> None:
    """Delete current user avatar and fallback to default avatar behavior."""
    deleted = delete_avatar(user)
    if not deleted:
        raise AppError("AVATAR_NOT_FOUND", "Avatar not found.", 404)
    return None
