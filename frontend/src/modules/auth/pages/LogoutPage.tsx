import { useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { clearSession } from "@/shared/session";

export function LogoutPage() {
  const nav = useNavigate();

  useEffect(() => {
    clearSession();
    nav("/login", { replace: true });
  }, [nav]);

  return (
    <div className="dc-card">
      <h1>Signing out…</h1>
      <p className="dc-sub">You will be redirected.</p>
    </div>
  );
}
