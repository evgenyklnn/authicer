const ACCESS = "authicer_access_token";
const PENDING = "authicer_totp_refresh";

export function setAccessToken(token: string | null) {
  if (token) sessionStorage.setItem(ACCESS, token);
  else sessionStorage.removeItem(ACCESS);
}

export function getAccessToken(): string | null {
  return sessionStorage.getItem(ACCESS);
}

export function setTotpPending(refreshToken: string | null) {
  if (refreshToken) sessionStorage.setItem(PENDING, refreshToken);
  else sessionStorage.removeItem(PENDING);
}

export function getTotpPending(): string | null {
  return sessionStorage.getItem(PENDING);
}

export function clearSession() {
  sessionStorage.removeItem(ACCESS);
  sessionStorage.removeItem(PENDING);
}
