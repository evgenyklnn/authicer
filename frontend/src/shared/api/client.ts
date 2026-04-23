import { clearSession } from "@/shared/session";
import type { ApiErrorResponse } from "./types";

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly requestId: string;

  constructor(status: number, body: ApiErrorResponse["error"]) {
    super(body.message);
    this.name = "ApiError";
    this.status = status;
    this.code = body.code;
    this.requestId = body.requestId;
  }
}

type FetchJsonOpts = RequestInit & { skipJson?: boolean };

function handleForcedRedirect(code: string) {
  if (code !== "USER_BANNED") return;
  clearSession();
  if (window.location.pathname !== "/banned") {
    window.location.replace("/banned");
  }
}

export async function fetchJson<T>(
  path: string,
  init?: FetchJsonOpts,
): Promise<T> {
  const { skipJson, headers: hdrs, ...rest } = init ?? {};
  const headers = new Headers(hdrs);
  if (!headers.has("Content-Type") && rest.body && !(rest.body instanceof FormData)) {
    headers.set("Content-Type", "application/json");
  }

  const res = await fetch(path, { ...rest, headers });

  if (skipJson) {
    if (!res.ok) {
      const errText = await res.text();
      let errData: unknown = null;
      if (errText) {
        try {
          errData = JSON.parse(errText) as unknown;
        } catch {
          throw new ApiError(res.status, {
            code: `HTTP_${res.status}`,
            message: errText.slice(0, 200),
            requestId: res.headers.get("X-Request-Id") ?? "",
          });
        }
      }
      const parsed = errData as Partial<ApiErrorResponse> | null;
      if (parsed?.error?.message && parsed.error.code) {
        handleForcedRedirect(parsed.error.code);
        throw new ApiError(res.status, {
          code: parsed.error.code,
          message: parsed.error.message,
          requestId: parsed.error.requestId ?? res.headers.get("X-Request-Id") ?? "",
        });
      }
      throw new ApiError(res.status, {
        code: `HTTP_${res.status}`,
        message: res.statusText,
        requestId: res.headers.get("X-Request-Id") ?? "",
      });
    }
    return undefined as T;
  }

  const text = await res.text();
  let data: unknown = null;
  if (text) {
    try {
      data = JSON.parse(text) as unknown;
    } catch {
      throw new ApiError(res.status, {
        code: `HTTP_${res.status}`,
        message: text.slice(0, 200),
        requestId: res.headers.get("X-Request-Id") ?? "",
      });
    }
  }

  if (!res.ok) {
    const err = data as Partial<ApiErrorResponse> | null;
    if (err?.error?.message && err.error.code) {
      handleForcedRedirect(err.error.code);
      throw new ApiError(res.status, {
        code: err.error.code,
        message: err.error.message,
        requestId: err.error.requestId ?? res.headers.get("X-Request-Id") ?? "",
      });
    }
    throw new ApiError(res.status, {
      code: `HTTP_${res.status}`,
      message: typeof data === "object" && data !== null && "detail" in data
        ? String((data as { detail: unknown }).detail)
        : res.statusText,
      requestId: res.headers.get("X-Request-Id") ?? "",
    });
  }

  return data as T;
}
