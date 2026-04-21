import { fetchJson } from "./client";
import type {
  KeysCreateRequest,
  KeysCreateResponse,
  KeysDeleteResponse,
  KeysGetResponse,
} from "./types";

function bearer(token: string): HeadersInit {
  return { Authorization: `Bearer ${token}` };
}

const ME = "/api/v1/me";

export function getApiKeys(accessToken: string) {
  return fetchJson<KeysGetResponse>(`${ME}/api-keys`, {
    headers: bearer(accessToken),
  });
}

export function createApiKey(accessToken: string, body: KeysCreateRequest) {
  return fetchJson<KeysCreateResponse>(`${ME}/api-keys`, {
    method: "POST",
    headers: bearer(accessToken),
    body: JSON.stringify(body),
  });
}

export function deleteApiKey(accessToken: string, keyId: string) {
  return fetchJson<KeysDeleteResponse>(`${ME}/api-keys/${encodeURIComponent(keyId)}`, {
    method: "DELETE",
    headers: bearer(accessToken),
  });
}

