import { fetchJson } from "./client";
import type {
  AdminApiKeyOut,
  AdminBanRequest,
  AdminBanResponse,
  AdminDeleteResponse,
  AdminIncidentsResponse,
  AdminIpLocationsResponse,
  AdminRoleResponse,
  AdminSessionsRevokeResponse,
  AdminUsersResponse,
} from "./types";

const ADMIN = "/api/v1/admin";

function bearer(token: string): HeadersInit {
  return { Authorization: `Bearer ${token}` };
}

export function deleteAdminApiKey(accessToken: string, keyId: string) {
  return fetchJson(`${ADMIN}/api-keys/${keyId}`, {
    method: 'DELETE',
    headers: bearer(accessToken),
  });
}

export function getAdminApiKeys(accessToken: string) {
  return fetchJson<{ api_keys: AdminApiKeyOut[] }>(`${ADMIN}/api-keys`, {
    headers: bearer(accessToken),
  });
}

export function getAdminUsers(accessToken: string) {
  return fetchJson<AdminUsersResponse>(`${ADMIN}/users`, {
    headers: bearer(accessToken),
  });
}

export function getAdminIpLocations(accessToken: string) {
  return fetchJson<AdminIpLocationsResponse>(`${ADMIN}/ip-locations`, {
    headers: bearer(accessToken),
  });
}

export function getAdminIncidents(
  accessToken: string,
  params?: {
    user_id?: string;
    incident_type?: string;
    notification_type?: string;
    limit?: number;
  },
) {
  const search = new URLSearchParams();
  if (params?.user_id) search.set("user_id", params.user_id);
  if (params?.incident_type) search.set("incident_type", params.incident_type);
  if (params?.notification_type) search.set("notification_type", params.notification_type);
  if (params?.limit) search.set("limit", String(params.limit));
  const suffix = search.size ? `?${search.toString()}` : "";
  return fetchJson<AdminIncidentsResponse>(`${ADMIN}/incidents${suffix}`, {
    headers: bearer(accessToken),
  });
}

export function banAdminUser(accessToken: string, userId: string, body: AdminBanRequest) {
  return fetchJson<AdminBanResponse>(`${ADMIN}/users/${encodeURIComponent(userId)}/ban`, {
    method: "POST",
    headers: bearer(accessToken),
    body: JSON.stringify(body),
  });
}

export function unbanAdminUser(accessToken: string, userId: string, body: AdminBanRequest) {
  return fetchJson<AdminBanResponse>(`${ADMIN}/users/${encodeURIComponent(userId)}/unban`, {
    method: "POST",
    headers: bearer(accessToken),
    body: JSON.stringify(body),
  });
}

export function changeAdminUserRole(accessToken: string, userId: string, body: AdminBanRequest) {
  return fetchJson<AdminRoleResponse>(`${ADMIN}/users/${encodeURIComponent(userId)}/change_right`, {
    method: "POST",
    headers: bearer(accessToken),
    body: JSON.stringify(body),
  });
}

export function deleteAdminUser(accessToken: string, userId: string) {
  return fetchJson<AdminDeleteResponse>(`${ADMIN}/users/${encodeURIComponent(userId)}`, {
    method: "DELETE",
    headers: bearer(accessToken),
  });
}

export function revokeAdminUserSessions(accessToken: string, userId: string) {
  return fetchJson<AdminSessionsRevokeResponse>(`${ADMIN}/users/${encodeURIComponent(userId)}/sessions/revoke`, {
    method: "POST",
    headers: bearer(accessToken),
  });
}
