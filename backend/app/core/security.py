import uuid
import secrets
import bcrypt
import jwt

from datetime import datetime, timedelta, timezone
from base64 import b64encode, urlsafe_b64decode, urlsafe_b64encode
from cryptography.hazmat.primitives.asymmetric import ed25519
from cryptography.hazmat.primitives import serialization

from app.core.config import settings
from app.models.user import UserRole


def _urlsafe_b64decode_nopad(value: str) -> bytes:
    """
    Decode base64url string that may come with or without '=' padding.
    """
    normalized = value.strip()
    normalized += "=" * (-len(normalized) % 4)
    return urlsafe_b64decode(normalized)


def _decode_jwt(token: str) -> dict | None:
    try:
        return jwt.decode(token, settings.jwt_secret_key, algorithms=["HS256"])
    except jwt.ExpiredSignatureError:
        return None
    except jwt.InvalidTokenError:
        return None


# bcrypt: cost = BCRYPT_ROUNDS (see OWASP / settings)
def hash_password(plain: str) -> str:
    """Hash plain password with bcrypt using configured cost."""
    hashed = bcrypt.hashpw(
        plain.encode("utf-8"),
        bcrypt.gensalt(rounds=settings.bcrypt_rounds),
    )
    return hashed.decode("ascii")

# verify password
def verify_password(plain: str, password_hash: str) -> bool:
    """Verify plain password against bcrypt hash."""
    try:
        return bcrypt.checkpw(
            plain.encode("utf-8"),
            password_hash.encode("ascii"),
        )
    except ValueError:
        return False

# create access token for JWT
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

# get user_id from JWT token, return user_id or None if token is invalid or expired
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

def generate_keys() -> tuple[bytes, str]:
    """
    Generate key pair Ed25519.
    Returns:
        public_key_bytes (bytes): 32 bytes of public keys
        secret_key_b64 (str): seed secret key base64
    """
    private_key = ed25519.Ed25519PrivateKey.generate()
    public_key = private_key.public_key()
    
    seed = private_key.private_bytes_raw()
    public_key_bytes = public_key.public_bytes_raw()
    
    secret_key_b64 = b64encode(seed).decode('ascii')
    return public_key_bytes, secret_key_b64

def generate_challenge() -> tuple[bytes, str]:
    """Generate a 32-byte random challenge and its URL-safe base64 encoding."""
    challenge_bytes = secrets.token_bytes(32)
    challenge_b64 = urlsafe_b64encode(challenge_bytes).decode('ascii')
    return (challenge_bytes, challenge_b64)

def verify_signature(public_key_bytes: bytes, message: bytes, signature_b64: str) -> bool:
    """
    Verify an Ed25519 signature using the raw public key.
    Returns True if the signature is valid, False otherwise.
    """
    try:
        signature = _urlsafe_b64decode_nopad(signature_b64)
        public_key = ed25519.Ed25519PublicKey.from_public_bytes(public_key_bytes)
        public_key.verify(signature, message)
        return True
    except Exception as e:
        print("VERIFY ERROR:", e)
        return False


def verify_api_secret_matches_public_key(secret_key_b64: str, public_key_bytes: bytes) -> bool:
    """
    Validate that the provided API secret (base64 seed/private key bytes)
    corresponds to the stored API public key.
    """
    try:
        seed = _urlsafe_b64decode_nopad(secret_key_b64)
        private_key = ed25519.Ed25519PrivateKey.from_private_bytes(seed)
        derived_public = private_key.public_key().public_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PublicFormat.Raw,
        )
        return secrets.compare_digest(derived_public, public_key_bytes)
    except Exception:
        return False


def derive_public_key_from_api_secret(secret_key_b64: str) -> bytes | None:
    """
    Derive Ed25519 public key bytes from API secret (base64 private seed bytes).
    Returns None when secret is malformed.
    """
    try:
        seed = _urlsafe_b64decode_nopad(secret_key_b64)
        private_key = ed25519.Ed25519PrivateKey.from_private_bytes(seed)
        return private_key.public_key().public_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PublicFormat.Raw,
        )
    except Exception:
        return None
