import { Link } from "react-router-dom";
import { getAccessToken } from "@/shared/session";
import { readJwtEmail } from "@/shared/jwt";

export function HomePage() {
  const token = getAccessToken();
  const email = token ? readJwtEmail(token) : null;

  if (!token) {
    return (
      <div className="dc-card dc-hero">
        <span className="dc-hero-eyebrow">Identity &amp; access</span>
        <h1>Welcome to Authicer</h1>
        <p className="dc-sub">Secure sign-in, OAuth, and optional authenticator 2FA — all in one flow.</p>
        <div className="dc-hero-actions">
          <Link to="/login" className="dc-btn dc-btn-primary" style={{ textAlign: "center" }}>
            Log in
          </Link>
          <Link to="/register" className="dc-btn dc-btn-ghost" style={{ textAlign: "center" }}>
            Create an account
          </Link>
        </div>
        <p className="dc-hero-links">
          <Link to="/oauth">Continue with OAuth</Link>
        </p>
      </div>
    );
  }

  return (
    <div className="dc-card dc-hero">
      <span className="dc-hero-eyebrow">Session</span>
      <h1>You are signed in</h1>
      <p className="dc-sub">
        {email ? (
          <>
            Signed in as <strong>{email}</strong>.
          </>
        ) : (
          "Session active."
        )}
      </p>
      <p className="dc-muted-box" style={{ marginTop: 0, textAlign: "left" }}>
        JWT is stored in <code>sessionStorage</code> for this tab only. Open{" "}
        <Link to="/app/settings">Settings</Link> for profile and password, or{" "}
        <Link to="/totp-setup">Security</Link> for authenticator-based 2FA.
      </p>
    </div>
  );
}
