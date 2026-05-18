from dataclasses import dataclass


@dataclass(frozen=True)
class OAuthProviderMeta:
    id: str
    authorize_url: str
    token_url: str
    scope: str


TELEGRAM = OAuthProviderMeta(
    id="telegram",
    authorize_url="https://oauth.telegram.org/auth",
    token_url="https://oauth.telegram.org/token",
    scope="openid profile phone",
)

GITHUB = OAuthProviderMeta(
    id="github",
    authorize_url="https://github.com/login/oauth/authorize",
    token_url="https://github.com/login/oauth/access_token",
    scope="read:user user:email",
)

OAUTH_PROVIDERS: dict[str, OAuthProviderMeta] = {
    TELEGRAM.id: TELEGRAM,
    GITHUB.id: GITHUB,
}

TELEGRAM_OIDC_ISSUER = "https://oauth.telegram.org"
TELEGRAM_JWKS_URL = "https://oauth.telegram.org/.well-known/jwks.json"
