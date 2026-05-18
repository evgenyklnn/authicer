import { Link } from "react-router-dom";

function startOAuth(provider: "telegram" | "github") {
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
        <button
          type="button"
          className="dc-btn dc-btn-oauth dc-btn-oauth--telegram"
          onClick={() => startOAuth("telegram")}
        >
          <img src="/media/telegram-plane.svg" alt="" className="dc-btn-oauth__icon" width={20} height={20} />
          Continue with Telegram
        </button>
        <button
          type="button"
          className="dc-btn dc-btn-oauth dc-btn-oauth--github"
          onClick={() => startOAuth("github")}
        >
          <img src="/media/github.svg" alt="" className="dc-btn-oauth__icon" width={20} height={20} />
          Continue with GitHub
        </button>
      </div>
      <div className="dc-muted-box">
        In @BotFather add your site under Bot Settings → Web Login (Allowed URLs) and set{" "}
        <code>OAUTH_CALLBACK_URL</code> to the backend callback, e.g.{" "}
        <code>https://authicer.waslab.top/api/v1/auth/oauth/callback</code>.
      </div>
      <p className="dc-sub" style={{ marginTop: "1.25rem", marginBottom: 0 }}>
        <Link to="/login">Back to email login</Link>
      </p>
    </div>
  );
}
