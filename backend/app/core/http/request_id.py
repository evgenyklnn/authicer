import uuid


def new_request_id() -> str:
    """Generate per-request UUID v7 (time-ordered), fallback to UUID v4."""
    if hasattr(uuid, "uuid7"):
        return str(uuid.uuid7())
    return str(uuid.uuid4())
