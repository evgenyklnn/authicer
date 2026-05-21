import { fetchJson } from "./client";
import type {
  IdpAppPublic,
  IdpAuthorizeRequest,
  IdpAuthorizeResponse,
  IdpConsentRequest,
  IdpConsentResponse,
  OAuthAppActionResponse,
  OAuthAppCreatedResponse,
  OAuthAppCreateRequest,
  OAuthAppOut,
  OAuthAppUpdateRequest,
  OAuthAppsListResponse,
} from "./types";

function bearer(token: string): HeadersInit {
  return { Authorization: `Bearer ${token}` };
}

const ME = "/api/v1/me";
const IDP = "/api/v1/idp";

// ---------- /me/oauth-apps (owner-authenticated) ----------

export function listOAuthApps(accessToken: string) {
  return fetchJson<OAuthAppsListResponse>(`${ME}/oauth-apps`, {
    headers: bearer(accessToken),
  });
}

export function createOAuthApp(accessToken: string, body: OAuthAppCreateRequest) {
  return fetchJson<OAuthAppCreatedResponse>(`${ME}/oauth-apps`, {
    method: "POST",
    headers: bearer(accessToken),
    body: JSON.stringify(body),
  });
}

export function updateOAuthApp(
  accessToken: string,
  appId: string,
  body: OAuthAppUpdateRequest,
) {
  return fetchJson<OAuthAppOut>(`${ME}/oauth-apps/${encodeURIComponent(appId)}`, {
    method: "PATCH",
    headers: bearer(accessToken),
    body: JSON.stringify(body),
  });
}

export function revokeOAuthApp(accessToken: string, appId: string) {
  return fetchJson<OAuthAppActionResponse>(
    `${ME}/oauth-apps/${encodeURIComponent(appId)}`,
    {
      method: "DELETE",
      headers: bearer(accessToken),
    },
  );
}

export function rotateOAuthAppSecret(accessToken: string, appId: string) {
  return fetchJson<OAuthAppCreatedResponse>(
    `${ME}/oauth-apps/${encodeURIComponent(appId)}/secret/rotate`,
    {
      method: "POST",
      headers: bearer(accessToken),
    },
  );
}

// ---------- /idp (consent page + server-to-server exchange) ----------

export function getIdpAppPublic(clientId: string) {
  return fetchJson<IdpAppPublic>(`${IDP}/apps/${encodeURIComponent(clientId)}/public`);
}

export function postIdpAuthorize(body: IdpAuthorizeRequest) {
  return fetchJson<IdpAuthorizeResponse>(`${IDP}/authorize`, {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export function postIdpConsent(body: IdpConsentRequest) {
  return fetchJson<IdpConsentResponse>(`${IDP}/consent`, {
    method: "POST",
    body: JSON.stringify(body),
  });
}
