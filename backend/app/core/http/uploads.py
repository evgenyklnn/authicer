from app.core.exceptions import AppError


def validate_upload_constraints(
    *,
    content_type: str | None,
    size_bytes: int,
    max_bytes: int,
    allowed_mime: set[str],
    unsupported_code: str = "UNSUPPORTED_MEDIA_TYPE",
    unsupported_message: str = "Unsupported file type.",
    too_large_code: str = "PAYLOAD_TOO_LARGE",
    too_large_message: str = "Uploaded file is too large.",
) -> str:
    """Validate MIME whitelist and payload size for uploaded files."""
    mime = (content_type or "").lower().strip()
    if mime not in allowed_mime:
        raise AppError(
            unsupported_code,
            unsupported_message,
            415,
        )
    if size_bytes > max_bytes:
        raise AppError(
            too_large_code,
            f"{too_large_message} Max size: {max_bytes} bytes.",
            413,
        )
    return mime
