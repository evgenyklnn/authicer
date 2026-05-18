import { fetchJson } from "./client";
import type {
  FingerprintGetDevicesResponse,
  FingerprintChallengeRequest,
  FingerprintChallengeResponse,
  FingerprintRegisterRequest,
  FingerprintRegisterResponse,
} from "./types";

const AUTH = "/api/v1/auth";

function spaClientApiKey(): string {
  const k = import.meta.env.VITE_SPA_CLIENT_API_KEY as string | undefined;
  if (!k?.trim()) {
    throw new Error(
      "VITE_SPA_CLIENT_API_KEY is missing. Set it at build time to match backend SPA_CLIENT_API_KEY.",
    );
  }
  return k.trim();
}

function bearer(token: string): HeadersInit {
  return { Authorization: `Bearer ${token}` };
}

/** Register device from the first-party UI (SPA key + session). */
export function deviceRegister(body: FingerprintRegisterRequest, accessToken: string) {
  return fetchJson<FingerprintRegisterResponse>(`${AUTH}/device-register`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "X-Api-Key": spaClientApiKey(),
      ...bearer(accessToken),
    },
    body: JSON.stringify(body),
  });
}

export function deviceChallenge(body: FingerprintChallengeRequest) {
  return fetchJson<FingerprintChallengeResponse>(`${AUTH}/device-challenge`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "X-Api-Key": spaClientApiKey(),
    },
    body: JSON.stringify(body),
  });
}

export function getDevices(accessToken: string) {
  return fetchJson<FingerprintGetDevicesResponse>(`${AUTH}/devices`, {
    headers: {
      ...bearer(accessToken),
      "X-Api-Key": spaClientApiKey(),
    },
  });
}

export function deleteDevice(accessToken: string, deviceId: string) {
  return fetchJson<void>(`${AUTH}/devices/${encodeURIComponent(deviceId)}`, {
    method: "DELETE",
    headers: {
      ...bearer(accessToken),
      "X-Api-Key": spaClientApiKey(),
    },
    skipJson: true,
  });
}
