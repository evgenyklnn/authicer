import uuid
import secrets
import bcrypt
import jwt

from datetime import datetime, timedelta, timezone
from base64 import b64encode, urlsafe_b64decode, urlsafe_b64encode
from cryptography.hazmat.primitives.asymmetric import ed25519

from app.core.config import settings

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
def create_access_token(user_id: uuid.UUID, email: str) -> str:
    """Create HS256 JWT access token with subject and email claims."""
    now = datetime.now(timezone.utc)
    expire = now + timedelta(minutes=settings.jwt_expire_minutes)
    payload = {
        "sub": str(user_id),
        "email": email,
        "iat": int(now.timestamp()), 
        "exp": int(expire.timestamp()),
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm="HS256")

# get user_id from JWT token, return user_id or None if token is invalid or expired
def get_id_from_token(token: str) -> uuid.UUID | None:
    """Decode JWT and return user id (sub) or None when token is invalid."""
    try:
        payload = jwt.decode(token, settings.jwt_secret_key, algorithms=["HS256"])
        user_id = uuid.UUID(payload["sub"])
        return user_id
    except jwt.ExpiredSignatureError:
        return None
    except jwt.InvalidTokenError:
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