import { useEffect, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { oauthCallback } from "@/shared/api/auth";
import { resolvePostLoginPath } from "@/shared/auth-routing";
import { ApiErrorDisplay } from "@/shared/components/ApiErrorDisplay";
import { setAccessToken, setTotpPending } from "@/shared/session";

export function OAuthCallbackPage() {
  const [params] = useSearchParams();
  const nav = useNavigate();
  const [err, setErr] = useState<unknown>(null);
  const [busy, setBusy] = useState(true);

  useEffect(() => {
    const error = params.get("error");
    const errorDescription = params.get("error_description");
    const code = params.get("code");
    const state = params.get("state");

    if (error) {
      setErr(
        new Error(
          errorDescription?.replace(/\+/g, " ") ?? error,
        ),
      );
      setBusy(false);
      return;
    }

    if (!code || !state) {
      setErr(new Error("Missing authorization code or state. Open this page only after the provider redirect."));
      setBusy(false);
      return;
    }

    let cancelled = false;
    (async () => {
      try {
        const search = params.toString();
        const res = await oauthCallback(search);
        if (cancelled) return;
        const tt = res.token_type.toLowerCase();
        if (tt === "refresh") {
          setTotpPending(res.access_token);
          nav("/verify-otp", { replace: true });
        } else {
          setAccessToken(res.access_token);
          setTotpPending(null);
          nav(await resolvePostLoginPath(res.access_token), { replace: true });
        }
      } catch (e) {
        if (!cancelled) {
          setErr(e);
          setBusy(false);
        }
      }
    })();

    return () => {
      cancelled = true;
    };
  }, [params, nav]);

  if (busy && !err) {
    return (
      <div className="dc-card">
        <h1>Signing you in…</h1>
        <p className="dc-sub">Completing OAuth with the server.</p>
        <div style={{ display: "flex", justifyContent: "center", padding: "1.5rem" }}>
          <span className="dc-spinner" style={{ width: "2rem", height: "2rem" }} />
        </div>
      </div>
    );
  }

  if (err) {
    return (
      <div className="dc-card">
        <h1>Could not sign in</h1>
        <p className="dc-sub">The identity provider or the server returned an error.</p>
        <ApiErrorDisplay error={err} />
        <div className="dc-row">
          <Link to="/oauth" className="dc-btn dc-btn-primary" style={{ flex: 1, textAlign: "center" }}>
            Try again
          </Link>
          <Link to="/login" className="dc-btn dc-btn-ghost" style={{ flex: 1, textAlign: "center" }}>
            Email login
          </Link>
        </div>
      </div>
    );
  }

  return null;
}
