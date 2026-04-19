import { ApiError } from "@/shared/api/client";

export function ApiErrorDisplay({ error }: { error: unknown }) {
  if (error instanceof ApiError) {
    return (
      <div className="dc-alert" role="alert">
        <strong>{error.code}</strong>
        <div>{error.message}</div>
        {error.requestId ? (
          <code style={{ display: "block", marginTop: "0.35rem" }}>
            Request-ID: {error.requestId}
          </code>
        ) : null}
      </div>
    );
  }
  if (error instanceof Error) {
    return (
      <div className="dc-alert" role="alert">
        {error.message}
      </div>
    );
  }
  return (
    <div className="dc-alert" role="alert">
      Something went wrong.
    </div>
  );
}
