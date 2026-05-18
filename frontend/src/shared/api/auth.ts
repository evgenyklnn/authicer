import { fetchJson } from "./client";
import type {
  LoginResponse,
  RegisterResponse,
  TotpRecoverResponse,
  TotpSetupResponse,
  TotpVerifyResponse,
} from "./types";

const AUTH = "/api/v1/auth";

export function register(email: string, password: string, ip: string) {
  return fetchJson<RegisterResponse>(`${AUTH}/register`, {
    method: "POST",
    body: JSON.stringify({ email, password, ip_address: ip }),
  });
}

export function login(email: string, password: string, ip: string) {
  return fetchJson<LoginResponse>(`${AUTH}/login`, {
    method: "POST",
    body: JSON.stringify({ email, password, ip_address: ip }),
  });
}

export function totpSetup(accessToken: string) {
  return fetchJson<TotpSetupResponse>(`${AUTH}/totp-setup`, {
    method: "POST",
    body: JSON.stringify({ access_token: accessToken }),
  });
}

export function totpVerify(refreshToken: string, code: string) {
  return fetchJson<TotpVerifyResponse>(`${AUTH}/totp-verify`, {
    method: "POST",
    body: JSON.stringify({ refresh_token: refreshToken, code }),
  });
}

export function totpRecover(refreshToken: string, recoveryCode: string) {
  return fetchJson<TotpRecoverResponse>(`${AUTH}/totp-recover`, {
    method: "POST",
    body: JSON.stringify({ refresh_token: refreshToken, recovery_code: recoveryCode }),
  });
}

export function logout() {
  return fetchJson<void>(`${AUTH}/logout`, {
    method: "POST",
    skipJson: true,
  });
}

/** Exchange OAuth code (browser must hit same path the provider redirected to). */
export function oauthCallback(search: string) {
  const q = search.startsWith("?") ? search : `?${search}`;
  return fetchJson<LoginResponse>(`${AUTH}/oauth/callback${q}`, { method: "GET" });
}
