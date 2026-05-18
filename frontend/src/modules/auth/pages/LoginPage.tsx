import { useEffect, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import FingerprintJS from "@fingerprintjs/fingerprintjs";
import { login } from "@/shared/api/auth";
import { resolvePostLoginPath } from "@/shared/auth-routing";
import { deviceChallenge } from "@/shared/api/fingerprint";
import { ApiErrorDisplay } from "@/shared/components/ApiErrorDisplay";
import { setAccessToken, setTotpPending } from "@/shared/session";

const APP_ID = import.meta.env.VITE_APP_ID ?? "authicer-web";

async function getClientIp(): Promise<string> {
  try {
    const response = await fetch("https://api.ipify.org?format=json");
    const data = await response.json();
    return data.ip;
  } catch {
    return "";
  }
}

function startOAuth(provider: "telegram" | "github") {
  window.location.href = `/api/v1/auth/oauth/${provider}/authorize`;
}

export function LoginPage() {
  const nav = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [deviceLoading, setDeviceLoading] = useState(false);
  const [err, setErr] = useState<unknown>(null);

  useEffect(() => {
    const code = searchParams.get("oauth_error");
    const message = searchParams.get("oauth_message");
    if (!code || !message) return;
    setErr(new Error(message));
    setSearchParams({}, { replace: true });
  }, [searchParams, setSearchParams]);

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    setErr(null);
    setLoading(true);
    try {
      const ip = await getClientIp();
      const res = await login(email, password, ip);
      const tt = res.token_type.toLowerCase();
      if (tt === "refresh") {
        setTotpPending(res.access_token);
        nav("/verify-otp");
      } else {
        setAccessToken(res.access_token);
        setTotpPending(null);
        nav(await resolvePostLoginPath(res.access_token));
      }
    } catch (e) {
      setErr(e);
    } finally {
      setLoading(false);
    }
  }

  async function onDeviceStart() {
    const emailTrimmed = email.trim();
    if (!emailTrimmed) {
      setErr(new Error("Email is required for device login."));
      return;
    }
    setErr(null);
    setDeviceLoading(true);
    try {
      const fp = await FingerprintJS.load();
      const result = await fp.get();
      const fingerprint = result.visitorId;
      const ip = await getClientIp();

      const res = await deviceChallenge({
        app_id: APP_ID,
        email: emailTrimmed,
        fingerprint,
        ip_address: ip,
      });
      if (res.status !== "200" || !res.token) {
        throw new Error("Device login failed or device is not registered for this API key.");
      }
      setAccessToken(res.token);
      setTotpPending(null);
      nav(await resolvePostLoginPath(res.token));
    } catch (e) {
      setErr(e);
    } finally {
      setDeviceLoading(false);
    }
  }

  return (
    <div className="dc-card">
      <h1>Log in</h1>
      <p className="dc-sub">Use your email and password.</p>
      {err ? <ApiErrorDisplay error={err} /> : null}
      <form onSubmit={onSubmit}>
        <div className="dc-field">
          <label htmlFor="login-email">Email</label>
          <input
            id="login-email"
            className="dc-input"
            type="email"
            autoComplete="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            required
          />
        </div>
        <div className="dc-field">
          <label htmlFor="login-pass">Password</label>
          <input
            id="login-pass"
            className="dc-input"
            type="password"
            autoComplete="current-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
          />
        </div>
        <button type="submit" className="dc-btn dc-btn-primary" disabled={loading || deviceLoading}>
          {loading ? <span className="dc-spinner" aria-hidden /> : null}
          {loading ? "Signing in..." : "Log in"}
        </button>
      </form>
      <div className="dc-divider">or</div>

      <div className="dc-row" style={{ marginTop: 0 }}>
        <div className="dc-oauth-squares" aria-label="OAuth providers">
          <button
            type="button"
            className="dc-oauth-square dc-oauth-square--telegram"
            onClick={() => startOAuth("telegram")}
            title="Continue with Telegram"
            aria-label="Continue with Telegram"
          >
            <span className="dc-oauth-square__icon dc-oauth-square__icon--telegram" aria-hidden>
              <img src="/media/telegram-plane.svg" alt="" width={22} height={22} />
            </span>
            <span className="dc-oauth-square__label">Telegram</span>
          </button>
          <button
            type="button"
            className="dc-oauth-square dc-oauth-square--github"
            onClick={() => startOAuth("github")}
            title="Continue with GitHub"
            aria-label="Continue with GitHub"
          >
            <span className="dc-oauth-square__icon dc-oauth-square__icon--github" aria-hidden>
              <img src="/media/github.svg" alt="" width={22} height={22} />
            </span>
            <span className="dc-oauth-square__label">GitHub</span>
          </button>
        </div>
        <button
          type="button"
          className="dc-btn dc-btn-ghost"
          style={{ flex: 1 }}
          onClick={() => void onDeviceStart()}
          disabled={deviceLoading || loading || !email.trim()}
          title={!email.trim() ? "Enter your email first to use device login." : "Log in with a registered device."}
        >
          {deviceLoading ? <span className="dc-spinner" aria-hidden /> : null}
          {deviceLoading ? "Checking..." : "Device"}
        </button>
      </div>

      <p className="dc-sub" style={{ marginBottom: 0, marginTop: "1.25rem" }}>
        New here? <Link to="/register">Create an account</Link>
      </p>
    </div>
  );
}