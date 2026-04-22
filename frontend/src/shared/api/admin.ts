import { fetchJson } from "./client";
import type { AdminBanRequest, AdminBanResponse, AdminRoleResponse, AdminUsersResponse } from "./types";

const ADMIN = "/api/v1/admin";

function bearer(token: string): HeadersInit {
  return { Authorization: `Bearer ${token}` };
}

export function getAdminUsers(accessToken: string) {
  return fetchJson<AdminUsersResponse>(`${ADMIN}/users`, {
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

export function unbanAdminUser(accessToken: string, userId: string) {
  return fetchJson<AdminBanResponse>(`${ADMIN}/${encodeURIComponent(userId)}/unban`, {
    method: "POST",
    headers: bearer(accessToken),
  });
}

export function makeAdminUser(accessToken: string, userId: string) {
  return fetchJson<AdminRoleResponse>(`${ADMIN}/${encodeURIComponent(userId)}/admin`, {
    method: "POST",
    headers: bearer(accessToken),
  });
}

export function makeRegularUser(accessToken: string, userId: string) {
  return fetchJson<AdminRoleResponse>(`${ADMIN}/${encodeURIComponent(userId)}/user`, {
    method: "POST",
    headers: bearer(accessToken),
  });
}
