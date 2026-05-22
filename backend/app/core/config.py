from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

_ROOT_ENV = Path(__file__).resolve().parents[3] / ".env"

_cfg: dict = {"env_file_encoding": "utf-8", "extra": "ignore"}
if _ROOT_ENV.is_file():
    _cfg["env_file"] = _ROOT_ENV


class Settings(BaseSettings):
    model_config = SettingsConfigDict(**_cfg)
    database_url: str
    # secret
    jwt_secret_key: str
    jwt_expire_minutes: int = 60

    # bcrypt rounds count
    bcrypt_rounds: int = 12

    oauth_callback_url: str = ""
    oauth_success_redirect_url: str = "http://127.0.0.1/oauth/success"
    oauth_state_expire_minutes: int = 10
    oauth_telegram_client_id: str = ""
    oauth_telegram_client_secret: str = ""
    oauth_github_client_id: str = ""
    oauth_github_client_secret: str = ""
    avatar_dir: str = "/app/storage/avatars"
    avatar_max_bytes: int = 2_000_000
    documents_dir: str = "/app/storage/documents"

    email: str = ""
    email_password: str = ""
    smtp_host: str = "localhost"
    smtp_port: int = 1025
    redis_url: str = "redis://localhost:6379/0"
    rate_limit_enabled: bool = True
    seed_admin_email: str = ""
    seed_admin_password: str = ""
    # Same value as frontend VITE_SPA_CLIENT_API_KEY (trusted first-party UI client).
    spa_client_api_key: str = ""
    spa_client_api_key_id: str = ""
    ip_lookup_base_url: str = "https://ipwho.is/"
    ip_lookup_timeout_seconds: float = 5.0

    # Session cookies: Secure flag on HTTPS (production). SameSite=Lax is set in code.
    cookie_secure: bool = False

    # CORS: browser access from other sites (not needed for same-origin SPA via nginx).
    cors_enabled: bool = False
    cors_allow_origins: str = ""
    cors_allow_credentials: bool = True

    # OAuth IDP: third-party apps (App B) integration.
    # idp_public_base_url is the public origin of Authicer used to build absolute consent URLs
    # passed inside `authicer-button.js`. Example: https://authicer.example.com
    idp_public_base_url: str = ""
    # TTL of authorization codes returned to App B (seconds). Codes are one-time-use.
    idp_code_ttl_seconds: int = 300
    # TTL of pending `request_id` between /idp/authorize and /idp/consent (seconds).
    idp_request_ttl_seconds: int = 600

settings = Settings()
