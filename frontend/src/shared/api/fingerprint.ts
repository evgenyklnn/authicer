import { fetchJson } from "./client";
import type {
  FingerprintChallengeRequest,
  FingerprintChallengeResponse,
  FingerprintRegisterRequest,
  FingerprintRegisterResponse,
  FingerprintVerifyRequest,
  FingerprintVerifyResponse,
} from "./types";

const AUTH = "/api/v1/auth";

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

