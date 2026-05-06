import { useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { logout } from "@/shared/api/auth";
import { clearSession } from "@/shared/session";

export function LogoutPage() {
  const nav = useNavigate();

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        await logout();
      } catch {
        // Best-effort: still clear local session and continue redirect.
      } finally {
        clearSession();
        if (!cancelled) {
          nav("/login", { replace: true });
        }
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [nav]);

  return (
    <div className="dc-card">
      <h1>Signing out…</h1>
      <p className="dc-sub">You will be redirected.</p>
    </div>
  );
}
