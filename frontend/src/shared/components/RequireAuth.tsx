import type { ReactNode } from "react";
import { useEffect, useState } from "react";
import { Navigate, useLocation } from "react-router-dom";
import { getMe } from "@/shared/api/me";
import { clearSession, getAccessToken } from "@/shared/session";

type Props = { children: ReactNode };

/** Redirects to /login when there is no access token (sessionStorage). */
export function RequireAuth({ children }: Props) {
  const token = getAccessToken();
  const location = useLocation();
  const [allowed, setAllowed] = useState<boolean | null>(null);

  useEffect(() => {
    if (!token) {
      setAllowed(false);
      return;
    }

    let cancelled = false;
    (async () => {
      try {
        await getMe(token);
        if (!cancelled) setAllowed(true);
      } catch {
        clearSession();
        if (!cancelled) setAllowed(false);
      }
    })();

    return () => {
      cancelled = true;
    };
  }, [token]);

  if (!token) {
    return <Navigate to="/login" state={{ from: location.pathname }} replace />;
  }

  if (allowed === null) {
    return (
      <div className="dc-card">
        <h1>Checking session</h1>
        <p className="dc-sub">Verifying your session.</p>
        <div style={{ display: "flex", justifyContent: "center", padding: "1.5rem" }}>
          <span className="dc-spinner" style={{ width: "2rem", height: "2rem" }} />
        </div>
      </div>
    );
  }

  if (!allowed) {
    return <Navigate to="/login" state={{ from: location.pathname }} replace />;
  }

  return <>{children}</>;
}
