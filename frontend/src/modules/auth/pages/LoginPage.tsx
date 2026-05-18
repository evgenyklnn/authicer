import { useEffect, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import FingerprintJS from "@fingerprintjs/fingerprintjs";
import * as ed from "@noble/ed25519";
import { login } from "@/shared/api/auth";
import { resolvePostLoginPath } from "@/shared/auth-routing";
import { deviceChallenge, deviceVerify } from "@/shared/api/fingerprint";
import { ApiErrorDisplay } from "@/shared/components/ApiErrorDisplay";
import { setAccessToken, setTotpPending } from "@/shared/session";

const APP_ID = import.meta.env.VITE_APP_ID ?? "authicer-web";

type PendingDeviceChallenge = {
  deviceId: string;
  challenge: string;
};

function startOAuth(provider: "telegram" | "github") {
  window.location.href = `/api/v1/auth/oauth/${provider}/authorize`;
}

function base64ToBytes(b64: string): Uint8Array {
  const bin = atob(b64);
  const out = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
  return out;
}

function base64UrlToBytes(b64url: string): Uint8Array {
  const b64 = b64url.replace(/-/g, "+").replace(/_/g, "/") + "===".slice((b64url.length + 3) % 4);
  return base64ToBytes(b64);
}

function bytesToBase64Url(bytes: Uint8Array): string {
  let bin = "";
  for (let i = 0; i < bytes.length; i++) bin += String.fromCharCode(bytes[i]);
  return btoa(bin).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/g, "");
}

export function LoginPage() {
  const nav = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [deviceLoading, setDeviceLoading] = useState(false);
  const [deviceSecret, setDeviceSecret] = useState("");
  const [devicePending, setDevicePending] = useState<PendingDeviceChallenge | null>(null);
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
      const res = await login(email, password);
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
    setDevicePending(null);
    setDeviceLoading(true);
    try {
      const fp = await FingerprintJS.load();
      const result = await fp.get();
      const fingerprint = result.visitorId;

      const res = await deviceChallenge({ app_id: APP_ID, email: emailTrimmed, fingerprint });
      if (res.status === "200") {
        if (!res.token) throw new Error("Server returned status=200 without token.");
        setAccessToken(res.token);
        setTotpPending(null);
        nav(await resolvePostLoginPath(res.token));
        return;
      }

      if (res.status === "202") {
        if (!res.device_id || !res.challenge) {
          throw new Error("Server returned status=202 without challenge/device_id.");
        }
        setDevicePending({ deviceId: String(res.device_id), challenge: res.challenge });
        return;
      }

      throw new Error(`Unexpected device-challenge status: ${res.status}`);
    } catch (e) {
      setErr(e);
    } finally {
      setDeviceLoading(false);
    }
  }

  async function onDeviceVerify() {
    if (!devicePending) {
      setErr(new Error("No pending challenge. Start device login again."));
      return;
    }
    const secret = deviceSecret.trim();
    if (!secret) {
      setErr(new Error("Secret key is required to sign challenge."));
      return;
    }

    setErr(null);
    setDeviceLoading(true);
    try {
      const seed = base64ToBytes(secret);
      const challenge = base64UrlToBytes(devicePending.challenge);
      const signatureBytes = await ed.signAsync(challenge, seed);
      const signature = bytesToBase64Url(signatureBytes);

      const ver = await deviceVerify({ device_id: devicePending.deviceId, signature });
      if (!ver.token) throw new Error("Server did not return token after device verification.");

      setAccessToken(ver.token);
      setTotpPending(null);
      nav(await resolvePostLoginPath(ver.token));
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
          onClick={onDeviceStart}
          disabled={deviceLoading || loading || !email.trim()}
          title={!email.trim() ? "Enter your email first to use device login." : "Log in with a registered device."}
        >
          {deviceLoading ? <span className="dc-spinner" aria-hidden /> : null}
          {deviceLoading ? "Checking..." : "Device"}
        </button>
      </div>

      {devicePending ? (
        <div className="dc-settings-section" aria-labelledby="device-login-verify-heading">
          <h2 id="device-login-verify-heading" className="dc-settings-h2">
            Verify Device Signature
          </h2>
          <p className="dc-sub" style={{ marginBottom: "0.75rem" }}>
            Device requires signature check. Paste your API secret key and confirm.
          </p>
          <div className="dc-field">
            <label htmlFor="device-login-secret">Secret key (base64 seed)</label>
            <input
              id="device-login-secret"
              className="dc-input"
              value={deviceSecret}
              onChange={(e) => setDeviceSecret(e.target.value)}
              autoComplete="off"
              placeholder="Paste secret_key from key creation"
              disabled={deviceLoading}
            />
          </div>
          <button
            type="button"
            className="dc-btn dc-btn-primary"
            onClick={onDeviceVerify}
            disabled={deviceLoading || !deviceSecret.trim()}
          >
            {deviceLoading ? <span className="dc-spinner" aria-hidden /> : null}
            {deviceLoading ? "Verifying..." : "Verify and log in"}
          </button>
        </div>
      ) : null}

      <p className="dc-sub" style={{ marginBottom: 0, marginTop: "1.25rem" }}>
        New here? <Link to="/register">Create an account</Link>
      </p>
    </div>
  );
}
