import { Link } from "react-router-dom";

function startOAuth(provider: "google" | "github") {
  window.location.href = `/api/v1/auth/oauth/${provider}/authorize`;
}

export function OAuthPage() {
  return (
    <div className="dc-card">
      <h1>Social sign-in</h1>
      <p className="dc-sub">
        You will be redirected to the provider. After success, the app completes sign-in on the
        callback route.
      </p>
      <div className="dc-oauth-grid">
        <button type="button" className="dc-btn dc-btn-primary" onClick={() => startOAuth("google")}>
          Continue with Google
        </button>
        <button type="button" className="dc-btn dc-btn-ghost" onClick={() => startOAuth("github")}>
          Continue with GitHub
        </button>
      </div>
      <div className="dc-muted-box">
        Register the OAuth redirect URL with your provider and set{" "}
        <code>OAUTH_CALLBACK_URL</code> to your frontend callback, e.g.{" "}
        <code>http://localhost:5173/oauth/callback</code>, so the browser returns here with{" "}
        <code>code</code> and <code>state</code>.
      </div>
      <p className="dc-sub" style={{ marginTop: "1.25rem", marginBottom: 0 }}>
        <Link to="/login">Back to email login</Link>
      </p>
    </div>
  );
}
