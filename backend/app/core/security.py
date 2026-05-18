import uuid
import secrets
import bcrypt
import jwt
import re
import string

from datetime import datetime, timedelta, timezone

from app.core.config import settings
from app.models.user import UserRole


def _decode_jwt(token: str) -> dict | None:
    try:
        return jwt.decode(token, settings.jwt_secret_key, algorithms=["HS256"])
    except jwt.ExpiredSignatureError:
        return None
    except jwt.InvalidTokenError:
        return None


def hash_password(plain: str) -> str:
    """Hash plain password with bcrypt using configured cost."""
    hashed = bcrypt.hashpw(
        plain.encode("utf-8"),
        bcrypt.gensalt(rounds=settings.bcrypt_rounds),
    )
    return hashed.decode("ascii")


def verify_password(plain: str, password_hash: str) -> bool:
    """Verify plain password against bcrypt hash."""
    try:
        return bcrypt.checkpw(
            plain.encode("utf-8"),
            password_hash.encode("ascii"),
        )
    except ValueError:
        return False


def create_access_token(
    user_id: uuid.UUID,
    email: str,
    role: UserRole | str,
    *,
    session_id: uuid.UUID | None = None,
) -> str:
    """Create HS256 JWT access token with subject and email claims."""
    now = datetime.now(timezone.utc)
    expire = now + timedelta(minutes=settings.jwt_expire_minutes)
    payload = {
        "sub": str(user_id),
        "sid": str(session_id) if session_id is not None else None,
        "email": email,
        "role": role.value if isinstance(role, UserRole) else str(role),
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
    }
    if payload["sid"] is None:
        payload.pop("sid", None)
    return jwt.encode(payload, settings.jwt_secret_key, algorithm="HS256")


def get_id_from_token(token: str) -> uuid.UUID | None:
    """Decode JWT and return user id (sub) or None when token is invalid."""
    payload = _decode_jwt(token)
    if not payload:
        return None
    try:
        return uuid.UUID(payload["sub"])
    except Exception:
        return None


def get_session_id_from_token(token: str) -> uuid.UUID | None:
    payload = _decode_jwt(token)
    if not payload:
        return None
    sid = payload.get("sid")
    if not sid:
        return None
    try:
        return uuid.UUID(str(sid))
    except Exception:
        return None


_API_KEY_NAME_RE = re.compile(r"^[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,62}[a-zA-Z0-9])?$")
_SECRET_HEX_LEN = 64


def validate_api_key_name(name: str) -> None:
    n = name.strip()
    if not n or len(n) > 64 or not _API_KEY_NAME_RE.match(n):
        raise ValueError(
            "Invalid key name: use 1–64 characters (letters, digits, hyphen; no underscores)."
        )


def generate_api_public_id(length: int = 12) -> str:
    alphabet = string.ascii_letters + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(length))


def generate_api_secret_hex() -> str:
    return secrets.token_hex(32)


def parse_composite_api_key(raw: str) -> tuple[str, str, str]:
    """
    Parse API key string: {name}_{public_id}_{secret_hex}.
    Name must not contain underscores (validated separately).
    """
    parts = raw.split("_", 2)
    if len(parts) != 3:
        raise ValueError("invalid format")
    name, public_id, secret_hex = parts[0], parts[1], parts[2]
    validate_api_key_name(name)
    if len(public_id) < 8 or len(public_id) > 32:
        raise ValueError("invalid public id")
    if not public_id.isalnum():
        raise ValueError("invalid public id")
    if len(secret_hex) != _SECRET_HEX_LEN:
        raise ValueError("invalid secret")
    try:
        bytes.fromhex(secret_hex)
    except ValueError:
        raise ValueError("invalid secret") from None
    return name, public_id, secret_hex
