import type { ReactNode } from "react";
import { useEffect, useState } from "react";
import { Navigate, useLocation } from "react-router-dom";
import { getMe } from "@/shared/api/me";
import { readJwtRole } from "@/shared/jwt";
import { getAccessToken } from "@/shared/session";

type Props = { children: ReactNode };

export function RequireAdmin({ children }: Props) {
  const token = getAccessToken();
  const role = token ? readJwtRole(token) : null;
  const location = useLocation();
  const [allowed, setAllowed] = useState<boolean | null>(null);

  useEffect(() => {
    if (!token) {
      setAllowed(false);
      return;
    }

    if (role === "admin") {
      setAllowed(true);
      return;
    }

    if (role) {
      setAllowed(false);
      return;
    }

    let cancelled = false;
    (async () => {
      try {
        const me = await getMe(token);
        if (!cancelled) setAllowed(me.role === "admin");
      } catch {
        if (!cancelled) setAllowed(false);
      }
    })();

    return () => {
      cancelled = true;
    };
  }, [role, token]);

  if (!token) {
    return <Navigate to="/login" state={{ from: location.pathname }} replace />;
  }

  if (allowed === null) {
    return (
      <div className="dc-card">
        <h1>Checking access</h1>
        <p className="dc-sub">Verifying administrator permissions.</p>
        <div style={{ display: "flex", justifyContent: "center", padding: "1.5rem" }}>
          <span className="dc-spinner" style={{ width: "2rem", height: "2rem" }} />
        </div>
      </div>
    );
  }

  if (!allowed) {
    return <Navigate to="/" replace />;
  }

  return <>{children}</>;
}
