import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { totpRecover } from "@/shared/api/auth";
import { resolvePostLoginPath } from "@/shared/auth-routing";
import { ApiErrorDisplay } from "@/shared/components/ApiErrorDisplay";
import { getTotpPending, setAccessToken, setTotpPending } from "@/shared/session";

export function RecoverTotpPage() {
  const nav = useNavigate();
  const [recoveryCode, setRecoveryCode] = useState("");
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
      const res = await totpRecover(refresh, recoveryCode.trim());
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
      <h1>Recover access</h1>
      <p className="dc-sub">Enter one of your saved recovery codes.</p>
      {err ? <ApiErrorDisplay error={err} /> : null}
      <form onSubmit={onSubmit}>
        <div className="dc-field">
          <label htmlFor="recovery">Recovery code</label>
          <input
            id="recovery"
            className="dc-input"
            autoComplete="off"
            value={recoveryCode}
            onChange={(e) => setRecoveryCode(e.target.value)}
            required
          />
        </div>
        <button type="submit" className="dc-btn dc-btn-primary" disabled={loading}>
          {loading ? <span className="dc-spinner" aria-hidden /> : null}
          {loading ? "Submitting…" : "Use recovery code"}
        </button>
      </form>
      <p className="dc-sub" style={{ marginTop: "1rem", marginBottom: 0 }}>
        <Link to="/verify-otp">Back to OTP</Link>
      </p>
    </div>
  );
}
