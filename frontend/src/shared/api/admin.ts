import { fetchJson } from "./client";
import type { AdminBanRequest, AdminBanResponse, AdminIpLocationsResponse, AdminRoleResponse, AdminUsersResponse } from "./types";

const ADMIN = "/api/v1/admin";

function bearer(token: string): HeadersInit {
  return { Authorization: `Bearer ${token}` };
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
