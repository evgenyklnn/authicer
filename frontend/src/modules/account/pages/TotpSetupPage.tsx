import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import QRCode from "react-qr-code";
import { totpSetup } from "@/shared/api/auth";
import { ApiErrorDisplay } from "@/shared/components/ApiErrorDisplay";
import { getAccessToken, setTotpPending } from "@/shared/session";

export function TotpSetupPage() {
  const nav = useNavigate();
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState<unknown>(null);
  const [url, setUrl] = useState<string | null>(null);
  const [codes, setCodes] = useState<string[] | null>(null);

  const token = getAccessToken();

  useEffect(() => {
    if (!token) nav("/login", { replace: true });
  }, [token, nav]);

  async function startSetup() {
    if (!token) return;
    setErr(null);
    setLoading(true);
    setUrl(null);
    setCodes(null);
    try {
      const res = await totpSetup(token);
      setUrl(res.totp_url);
      setCodes(res.reserve_codes);
      setTotpPending(res.refresh_token);
    } catch (e) {
      setErr(e);
    } finally {
      setLoading(false);
    }
  }

  function continueVerify() {
    nav("/verify-otp");
  }

  if (!token) return null;

  return (
    <div className="dc-card">
      <h1>Authenticator setup</h1>
      <p className="dc-sub">
        Generate a secret and scan the QR code, or add the otpauth URI manually. Save recovery codes
        offline.
      </p>
      {err ? <ApiErrorDisplay error={err} /> : null}

      {!url ? (
        <button type="button" className="dc-btn dc-btn-primary" onClick={startSetup} disabled={loading}>
          {loading ? <span className="dc-spinner" aria-hidden /> : null}
          {loading ? "Preparing…" : "Generate setup"}
        </button>
      ) : (
        <>
          <div style={{ display: "flex", justifyContent: "center", padding: "1rem", background: "#fff" }}>
            <QRCode value={url} size={180} />
          </div>
          <p className="dc-muted-box" style={{ fontSize: "0.75rem" }}>
            {url}
          </p>
          <p style={{ fontWeight: 600, fontSize: "0.85rem", margin: "1rem 0 0" }}>Recovery codes</p>
          <pre className="dc-codes">{codes?.join("\n")}</pre>
          <button type="button" className="dc-btn dc-btn-primary" style={{ marginTop: "1rem" }} onClick={continueVerify}>
            I added the account — enter OTP
          </button>
        </>
      )}

      <p className="dc-sub" style={{ marginTop: "1.25rem", marginBottom: 0 }}>
        <Link to="/app/settings">Back to settings</Link>
      </p>
    </div>
  );
}
