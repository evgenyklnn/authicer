import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { totpVerify } from "@/shared/api/auth";
import { resolvePostLoginPath } from "@/shared/auth-routing";
import { ApiErrorDisplay } from "@/shared/components/ApiErrorDisplay";
import { getTotpPending, setAccessToken, setTotpPending } from "@/shared/session";

export function VerifyOtpPage() {
  const nav = useNavigate();
  const [code, setCode] = useState("");
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState<unknown>(null);

  useEffect(() => {
    if (!getTotpPending()) nav("/login", { replace: true });
  }, [nav]);

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    const refresh = getTotpPending();
    if (!refresh) return;
    setErr(null);
    setLoading(true);
    try {
      const res = await totpVerify(refresh, code.replace(/\s/g, ""));
      setAccessToken(res.access_token);
      setTotpPending(null);
      nav(await resolvePostLoginPath(res.access_token), { replace: true });
    } catch (e) {
      setErr(e);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="dc-card">
      <h1>Two-factor authentication</h1>
      <p className="dc-sub">Enter the 6-digit code from your authenticator app.</p>
      {err ? <ApiErrorDisplay error={err} /> : null}
      <form onSubmit={onSubmit}>
        <div className="dc-field">
          <label htmlFor="otp">One-time code</label>
          <input
            id="otp"
            className="dc-input"
            inputMode="numeric"
            autoComplete="one-time-code"
            value={code}
            onChange={(e) => setCode(e.target.value)}
            placeholder="000000"
            required
          />
        </div>
        <button type="submit" className="dc-btn dc-btn-primary" disabled={loading}>
          {loading ? <span className="dc-spinner" aria-hidden /> : null}
          {loading ? "Verifying…" : "Verify"}
        </button>
      </form>
      <p className="dc-sub" style={{ marginTop: "1rem", marginBottom: 0 }}>
        <Link to="/recover-totp">Lost your authenticator?</Link>
      </p>
    </div>
  );
}
