import { useEffect, useState } from "react";
import { Navigate } from "react-router-dom";
import { HomePage } from "@/modules/home/pages/HomePage";
import { resolvePostLoginPath } from "@/shared/auth-routing";
import { readJwtRole } from "@/shared/jwt";
import { getAccessToken } from "@/shared/session";

export function RoleHomePage() {
  const token = getAccessToken();
  const role = token ? readJwtRole(token) : null;
  const [target, setTarget] = useState<string | null>(null);

  useEffect(() => {
    if (!token) {
      setTarget("/");
      return;
    }

    if (role === "admin") {
      setTarget("/flvby");
      return;
    }

    if (role) {
      setTarget("/");
      return;
    }

    let cancelled = false;
    (async () => {
      const next = await resolvePostLoginPath(token);
      if (!cancelled) setTarget(next);
    })();

    return () => {
      cancelled = true;
    };
  }, [role, token]);

  if (!token) {
    return <HomePage />;
  }

  if (target === null) {
    return (
      <div className="dc-card">
        <h1>Loading workspace</h1>
        <p className="dc-sub">Checking your role and preparing the right home page.</p>
        <div style={{ display: "flex", justifyContent: "center", padding: "1.5rem" }}>
          <span className="dc-spinner" style={{ width: "2rem", height: "2rem" }} />
        </div>
      </div>
    );
  }

  if (target !== "/") {
    return <Navigate to={target} replace />;
  }

  return <HomePage />;
}
