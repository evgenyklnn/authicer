import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { resolvePostLoginPath } from "@/shared/auth-routing";
import { setAccessToken, setTotpPending } from "@/shared/session";

/**
 * Бэкенд редиректит сюда после OAuth: #access_token=...&token_type=...
 */
export function OAuthSuccessPage() {
  const nav = useNavigate();
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    (async () => {
      const hash = window.location.hash.startsWith("#") ? window.location.hash.slice(1) : window.location.hash;
      const params = new URLSearchParams(hash);
      const access = params.get("access_token");
      const tt = (params.get("token_type") ?? "bearer").toLowerCase();

      if (!access) {
        setErr("No token in URL. Open this page only after signing in with GitHub or Telegram.");
        return;
      }

      if (tt === "refresh") {
        setTotpPending(access);
        window.history.replaceState(null, "", window.location.pathname);
        nav("/verify-otp", { replace: true });
      } else {
        setAccessToken(access);
        setTotpPending(null);
        window.history.replaceState(null, "", window.location.pathname);
        nav(await resolvePostLoginPath(access), { replace: true });
      }
    })();
  }, [nav]);

  if (err) {
    return (
      <div className="dc-card">
        <h1>Sign-in incomplete</h1>
        <p className="dc-alert">{err}</p>
      </div>
    );
  }

  return (
    <div className="dc-card">
      <h1>Signing you in…</h1>
      <p className="dc-sub">Finishing login.</p>
      <div style={{ display: "flex", justifyContent: "center", padding: "1.5rem" }}>
        <span className="dc-spinner" style={{ width: "2rem", height: "2rem" }} />
      </div>
    </div>
  );
}
