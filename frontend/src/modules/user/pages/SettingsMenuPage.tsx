import { Link } from "react-router-dom";

export function SettingsMenuPage() {
  return (
    <div className="dc-card">
      <h1>Settings</h1>
      <p className="dc-sub">Manage account security and API access.</p>

      <div className="dc-menu-grid" role="list">
        <Link to="/app/settings/profile" className="dc-menu-item" role="listitem">
          <div className="dc-menu-item__title">Profile</div>
          <div className="dc-menu-item__sub">Edit avatar and password</div>
        </Link>
        <Link to="/devices" className="dc-menu-item" role="listitem">
          <div className="dc-menu-item__title">Devices</div>
          <div className="dc-menu-item__sub">Fingerprint registration</div>
        </Link>
        <Link to="/app/api-keys" className="dc-menu-item" role="listitem">
          <div className="dc-menu-item__title">API keys</div>
          <div className="dc-menu-item__sub">Create and copy external API key</div>
        </Link>
        <Link to="/app/oauth-apps" className="dc-menu-item" role="listitem">
          <div className="dc-menu-item__title">OAuth applications</div>
          <div className="dc-menu-item__sub">
            OAuth-приложения (App B): Client ID / Secret для аутентификации по устройству
          </div>
        </Link>
        <Link to="/app/api-docs" className="dc-menu-item" role="listitem">
          <div className="dc-menu-item__title">API docs</div>
          <div className="dc-menu-item__sub">REST API for external clients</div>
        </Link>
        <Link to="/totp-setup" className="dc-menu-item" role="listitem">
          <div className="dc-menu-item__title">TOTP</div>
          <div className="dc-menu-item__sub">Set up authenticator (2FA)</div>
        </Link>
      </div>

      <p className="dc-sub" style={{ marginTop: "1.25rem", marginBottom: 0 }}>
        <Link to="/">Home</Link>
      </p>
    </div>
  );
}

