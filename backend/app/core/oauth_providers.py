from dataclasses import dataclass


@dataclass(frozen=True)
class OAuthProviderMeta:
    id: str
    authorize_url: str
    token_url: str
    scope: str


GOOGLE = OAuthProviderMeta(
    id="google",
    authorize_url="https://accounts.google.com/o/oauth2/v2/auth",
    token_url="https://oauth2.googleapis.com/token",
    scope="openid email profile",
)

GITHUB = OAuthProviderMeta(
    id="github",
    authorize_url="https://github.com/login/oauth/authorize",
    token_url="https://github.com/login/oauth/access_token",
    scope="read:user user:email",
)

OAUTH_PROVIDERS: dict[str, OAuthProviderMeta] = {
    GOOGLE.id: GOOGLE,
    GITHUB.id: GITHUB,
}
