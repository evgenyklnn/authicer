import { ApiError, fetchJson } from "./client";
import type { DocumentsListResponse, MeResponse } from "./types";

/** Client-side avatar size limit (10 MB). */
export const AVATAR_MAX_BYTES = 10 * 1024 * 1024;

export function validateAvatarFileSize(file: File): void {
  if (file.size > AVATAR_MAX_BYTES) {
    throw new Error("File is too large. Maximum size is 10 MB.");
  }
}

function bearer(token: string): HeadersInit {
  return { Authorization: `Bearer ${token}` };
}

/** Current user profile from GET /api/v1/me */
export function getMe(accessToken: string) {
  return fetchJson<MeResponse>("/api/v1/me", {
    headers: bearer(accessToken),
  });
}

/** Change password; backend returns 204 with empty body */
export function changePassword(
  accessToken: string,
  currentPassword: string,
  newPassword: string,
) {
  return fetchJson<void>("/api/v1/me/password", {
    method: "POST",
    headers: bearer(accessToken),
    body: JSON.stringify({
      current_password: currentPassword,
      new_password: newPassword,
    }),
    skipJson: true,
  });
}

/** Upload avatar (multipart). Backend returns 204 */
export async function uploadAvatar(accessToken: string, file: File): Promise<void> {
  validateAvatarFileSize(file);
  const body = new FormData();
  body.append("file", file);
  const res = await fetch("/api/v1/me/avatar", {
    method: "POST",
    headers: bearer(accessToken) as Record<string, string>,
    body,
  });
  if (res.ok) return;
  const text = await res.text();
  let data: unknown = null;
  if (text) {
    try {
      data = JSON.parse(text) as unknown;
    } catch {
      /* ignore */
    }
  }
  const err = data as { error?: { code: string; message: string; requestId: string } } | null;
  if (err?.error?.code && err.error.message) {
    throw new ApiError(res.status, {
      code: err.error.code,
      message: err.error.message,
      requestId: err.error.requestId ?? res.headers.get("X-Request-Id") ?? "",
    });
  }
  throw new Error(`HTTP ${res.status}`);
}

/** Remove avatar. Backend returns 204 or 404 */
export function deleteAvatar(accessToken: string) {
  return fetchJson<void>("/api/v1/me/avatar", {
    method: "DELETE",
    headers: bearer(accessToken),
    skipJson: true,
  });
}

/** Fetch avatar bytes for <img>; caller should revoke object URL when done */
export async function fetchAvatarBlobUrl(accessToken: string): Promise<string | null> {
  const res = await fetch("/api/v1/me/avatar", {
    headers: bearer(accessToken) as Record<string, string>,
  });
  if (res.status === 404) return null;
  if (!res.ok) {
    const text = await res.text();
    let data: unknown = null;
    if (text) {
      try {
        data = JSON.parse(text) as unknown;
      } catch {
        /* ignore */
      }
    }
    const err = data as { error?: { code: string; message: string; requestId: string } } | null;
    if (err?.error?.code && err.error.message) {
      throw new ApiError(res.status, {
        code: err.error.code,
        message: err.error.message,
        requestId: err.error.requestId ?? res.headers.get("X-Request-Id") ?? "",
      });
    }
    throw new Error(`HTTP ${res.status}`);
  }
  const blob = await res.blob();
  return URL.createObjectURL(blob);
}

export async function uploadDocument(accessToken: string, file: File) {
  const body = new FormData();
  body.append("file", file);
  const res = await fetch("/api/v1/me/documents", {
    method: "POST",
    headers: bearer(accessToken) as Record<string, string>,
    body,
  });
  if (res.ok) return;
  const text = await res.text();
  let data: unknown = null;
  if (text) {
    try {
      data = JSON.parse(text) as unknown;
    } catch {
      /* ignore */
    }
  }
  const err = data as { error?: { code: string; message: string; requestId: string } } | null;
  if (err?.error?.code && err.error.message) {
    throw new ApiError(res.status, {
      code: err.error.code,
      message: err.error.message,
      requestId: err.error.requestId ?? res.headers.get("X-Request-Id") ?? "",
    });
  }
  throw new Error(`HTTP ${res.status}`);
}

export function getDocuments(accessToken: string) {
  return fetchJson<DocumentsListResponse>("/api/v1/me/documents", {
    headers: bearer(accessToken),
  });
}

export function deleteDocument(accessToken: string, documentId: string) {
  return fetchJson<void>(`/api/v1/me/documents/${encodeURIComponent(documentId)}`, {
    method: "DELETE",
    headers: bearer(accessToken),
    skipJson: true,
  });
}
