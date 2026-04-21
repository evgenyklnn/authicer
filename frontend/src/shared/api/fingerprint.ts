import { fetchJson } from "./client";
import type {
  FingerprintGetDevicesResponse,
  FingerprintChallengeRequest,
  FingerprintChallengeResponse,
  FingerprintRegisterRequest,
  FingerprintRegisterResponse,
  FingerprintVerifyRequest,
  FingerprintVerifyResponse,
} from "./types";

const AUTH = "/api/v1/auth";

function bearer(token: string): HeadersInit {
  return { Authorization: `Bearer ${token}` };
}

export function deviceRegister(body: FingerprintRegisterRequest) {
  return fetchJson<FingerprintRegisterResponse>(`${AUTH}/device-register`, {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export function deviceVerify(body: FingerprintVerifyRequest) {
  return fetchJson<FingerprintVerifyResponse>(`${AUTH}/device-verify`, {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export function deviceChallenge(body: FingerprintChallengeRequest) {
  return fetchJson<FingerprintChallengeResponse>(`${AUTH}/device-challenge`, {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export function getDevices(accessToken: string) {
  return fetchJson<FingerprintGetDevicesResponse>(`${AUTH}/devices`, {
    headers: bearer(accessToken),
  });
}

export function deleteDevice(accessToken: string, deviceId: string) {
  return fetchJson<void>(`${AUTH}/devices/${encodeURIComponent(deviceId)}`, {
    method: "DELETE",
    headers: bearer(accessToken),
    skipJson: true,
  });
}

