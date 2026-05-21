from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, HttpUrl, field_validator


# ---------- /me/oauth-apps (management) ----------


class OAuthAppCreateIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=2000)
    homepage_url: HttpUrl | None = None
    redirect_uris: list[HttpUrl] = Field(min_length=1, max_length=10)
    allowed_origins: list[HttpUrl] = Field(default_factory=list, max_length=10)

    @field_validator("redirect_uris", "allowed_origins")
    @classmethod
    def _strip_duplicates(cls, value: list[HttpUrl]) -> list[HttpUrl]:
        seen: set[str] = set()
        unique: list[HttpUrl] = []
        for v in value:
            s = str(v)
            if s not in seen:
                seen.add(s)
                unique.append(v)
        return unique


class OAuthAppUpdateIn(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=2000)
    homepage_url: HttpUrl | None = None
    redirect_uris: list[HttpUrl] | None = Field(default=None, min_length=1, max_length=10)
    allowed_origins: list[HttpUrl] | None = Field(default=None, max_length=10)


class OAuthAppOut(BaseModel):
    id: UUID
    client_id: str
    name: str
    description: str | None
    homepage_url: str | None
    redirect_uris: list[str]
    allowed_origins: list[str]
    client_secret_hint: str
    created_at: datetime
    revoked_at: datetime | None


class OAuthAppsListResponse(BaseModel):
    status: str
    apps: list[OAuthAppOut]


class OAuthAppCreatedOut(BaseModel):
    status: str
    app: OAuthAppOut
    # full client_secret returned exactly once at creation/rotation
    client_secret: str


class OAuthAppActionResponse(BaseModel):
    status: str
    message: str


# ---------- /idp public-facing schemas ----------


class IdpAppPublicOut(BaseModel):
    """Public metadata about a registered app shown on the consent page."""

    client_id: str
    name: str
    description: str | None
    homepage_url: str | None


class IdpAuthorizeIn(BaseModel):
    client_id: str = Field(min_length=8, max_length=64)
    redirect_uri: str = Field(min_length=1, max_length=2048)
    login: str = Field(min_length=1, max_length=320)
    intent: Literal["register", "verify"]
    state: str | None = Field(default=None, max_length=512)


class IdpAuthorizeOut(BaseModel):
    """Response to /idp/authorize: SPA receives a short-lived request_id."""

    status: str
    request_id: UUID
    intent: Literal["register", "verify"]
    external_login: str
    app: IdpAppPublicOut
    expires_at: datetime


class IdpConsentIn(BaseModel):
    request_id: UUID
    fingerprint: str = Field(min_length=4, max_length=2048)
    consent: bool = True
    link_to_account: bool = False


class IdpConsentOut(BaseModel):
    status: str
    redirect_url: str


class IdpExchangeIn(BaseModel):
    client_id: str = Field(min_length=8, max_length=64)
    client_secret: str = Field(min_length=8, max_length=256)
    code: str = Field(min_length=8, max_length=256)


class IdpExchangeOut(BaseModel):
    status: str
    kind: Literal["register", "verify"]
    client_id: str
    external_login: str
    verified: bool | None = None
    device_id: UUID | None = None
    fingerprint_registered: bool | None = None
