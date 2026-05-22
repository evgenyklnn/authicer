import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { ApiErrorDisplay } from "@/shared/components/ApiErrorDisplay";
import {
  createOAuthApp,
  listOAuthApps,
  revokeOAuthApp,
  rotateOAuthAppSecret,
} from "@/shared/api/idp";
import { getAccessToken } from "@/shared/session";
import type { OAuthAppOut } from "@/shared/api/types";

function formatWhen(iso: string | null) {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString();
}

function parseLines(value: string): string[] {
  return value
    .split(/\r?\n/)
    .map((s) => s.trim())
    .filter((s) => s.length > 0);
}

export function OAuthAppsPage() {
  const token = getAccessToken();
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState<unknown>(null);
  const [apps, setApps] = useState<OAuthAppOut[]>([]);

  const [name, setName] = useState("");
  const [homepage, setHomepage] = useState("");
  const [redirectUris, setRedirectUris] = useState("");
  const [allowedOrigins, setAllowedOrigins] = useState("");
  const [createBusy, setCreateBusy] = useState(false);

  const [revokeBusyId, setRevokeBusyId] = useState<string | null>(null);
  const [rotateBusyId, setRotateBusyId] = useState<string | null>(null);

  /** Plaintext secrets only kept client-side for apps created/rotated in this session. */
  const [secretByAppId, setSecretByAppId] = useState<Record<string, string>>({});
  const [revealedId, setRevealedId] = useState<string | null>(null);

  async function refresh() {
    if (!token) return;
    setErr(null);
    setLoading(true);
    try {
      const res = await listOAuthApps(token);
      setApps(res.apps ?? []);
    } catch (e) {
      setErr(e);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    if (!token) return;
    let cancelled = false;
    (async () => {
      if (cancelled) return;
      await refresh();
    })();
    return () => {
      cancelled = true;
    };
  }, [token]);

  const rows = useMemo(() => {
    return [...apps].sort((a, b) => (a.created_at < b.created_at ? 1 : -1));
  }, [apps]);

  if (!token) return null;

  return (
    <div className="dc-card">
      <h1>OAuth applications</h1>
      <p className="dc-sub">
        Register third-party applications that use Authicer as an identity provider.
        Each application receives a Client ID and a one-time Client Secret used for
        the device-fingerprint redirect flow.
      </p>

      {err ? <ApiErrorDisplay error={err} /> : null}

      <section className="dc-settings-section" aria-labelledby="oauth-apps-create-heading">
        <h2 id="oauth-apps-create-heading" className="dc-settings-h2">
          Register new application
        </h2>
        <div className="dc-field">
          <label htmlFor="oauth-app-name">Name</label>
          <input
            id="oauth-app-name"
            className="dc-input"
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="My Partner App"
            disabled={createBusy}
            maxLength={120}
          />
        </div>
        <div className="dc-field">
          <label htmlFor="oauth-app-homepage">Homepage URL</label>
          <input
            id="oauth-app-homepage"
            className="dc-input"
            type="url"
            value={homepage}
            onChange={(e) => setHomepage(e.target.value)}
            placeholder="https://example.com"
            disabled={createBusy}
          />
        </div>
        <div className="dc-field">
          <label htmlFor="oauth-app-redirects">Redirect URIs (one per line)</label>
          <textarea
            id="oauth-app-redirects"
            className="dc-input"
            value={redirectUris}
            onChange={(e) => setRedirectUris(e.target.value)}
            rows={3}
            placeholder="https://example.com/authicer/callback"
            disabled={createBusy}
          />
        </div>
        <div className="dc-field">
          <label htmlFor="oauth-app-origins">Allowed browser origins (optional, one per line)</label>
          <textarea
            id="oauth-app-origins"
            className="dc-input"
            value={allowedOrigins}
            onChange={(e) => setAllowedOrigins(e.target.value)}
            rows={2}
            placeholder="https://example.com"
            disabled={createBusy}
          />
        </div>
        <button
          type="button"
          className="dc-btn dc-btn-primary"
          disabled={createBusy || !name.trim() || parseLines(redirectUris).length === 0}
          onClick={async () => {
            const trimmed = name.trim();
            const uris = parseLines(redirectUris);
            const origins = parseLines(allowedOrigins);
            if (!trimmed || uris.length === 0) return;
            setErr(null);
            setCreateBusy(true);
            try {
              const created = await createOAuthApp(token, {
                name: trimmed,
                homepage_url: homepage.trim() || null,
                redirect_uris: uris,
                allowed_origins: origins,
              });
              setName("");
              setHomepage("");
              setRedirectUris("");
              setAllowedOrigins("");
              setSecretByAppId((p) => ({ ...p, [created.app.id]: created.client_secret }));
              setRevealedId(created.app.id);
              await refresh();
            } catch (e) {
              setErr(e);
            } finally {
              setCreateBusy(false);
            }
          }}
        >
          {createBusy ? "Creating…" : "Register application"}
        </button>
      </section>

      <section className="dc-settings-section" aria-labelledby="oauth-apps-list-heading">
        <h2 id="oauth-apps-list-heading" className="dc-settings-h2">
          Your applications
        </h2>

        {loading ? (
          <p className="dc-sub">Loading…</p>
        ) : rows.length === 0 ? (
          <p className="dc-sub">No applications yet.</p>
        ) : (
          <div className="dc-key-table" role="table" aria-label="OAuth applications list">
            <div className="dc-key-table__head" role="row">
              <div role="columnheader">Name</div>
              <div role="columnheader">Client ID / Secret</div>
              <div role="columnheader">Redirect URIs</div>
              <div role="columnheader">Status</div>
              <div role="columnheader" aria-label="Actions" />
            </div>
            {rows.map((a) => {
              const secret = secretByAppId[a.id];
              const showSecret = revealedId === a.id && Boolean(secret);
              const isRevoked = a.revoked_at !== null;
              return (
                <div className="dc-key-table__row" role="row" key={a.id}>
                  <div role="cell" className="dc-key-table__name">
                    <div>{a.name}</div>
                    {a.homepage_url ? (
                      <a
                        className="dc-sub"
                        href={a.homepage_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        style={{ fontSize: "0.8rem" }}
                      >
                        {a.homepage_url}
                      </a>
                    ) : null}
                    <div className="dc-sub" style={{ fontSize: "0.75rem", marginTop: "0.2rem" }}>
                      Created {formatWhen(a.created_at)}
                    </div>
                  </div>
                  <div role="cell" className="dc-key-table__name" style={{ minWidth: 0 }}>
                    <div>
                      <span className="dc-sub" style={{ fontSize: "0.75rem" }}>client_id</span>
                      <code
                        className="dc-key-table__mono"
                        style={{ display: "block", wordBreak: "break-all" }}
                      >
                        {a.client_id}
                      </code>
                    </div>
                    <div style={{ marginTop: "0.4rem" }}>
                      <span className="dc-sub" style={{ fontSize: "0.75rem" }}>client_secret</span>
                      <code
                        className="dc-key-table__mono"
                        style={{ display: "block", wordBreak: "break-all" }}
                      >
                        {showSecret ? secret : `${a.client_secret_hint}…`}
                      </code>
                      {secret ? (
                        <div style={{ marginTop: "0.35rem" }}>
                          <button
                            type="button"
                            className="dc-btn dc-btn-ghost dc-btn-inline"
                            onClick={() => setRevealedId((id) => (id === a.id ? null : a.id))}
                          >
                            {revealedId === a.id ? "Mask" : "Reveal"}
                          </button>
                          {showSecret ? (
                            <button
                              type="button"
                              className="dc-btn dc-btn-ghost dc-btn-inline"
                              onClick={() => void navigator.clipboard.writeText(secret)}
                            >
                              Copy
                            </button>
                          ) : null}
                        </div>
                      ) : (
                        <p
                          className="dc-sub"
                          style={{ margin: "0.35rem 0 0", fontSize: "0.75rem" }}
                        >
                          Full secret is shown only at creation/rotation.
                        </p>
                      )}
                    </div>
                  </div>
                  <div role="cell" style={{ minWidth: 0 }}>
                    <ul style={{ margin: 0, padding: 0, listStyle: "none" }}>
                      {a.redirect_uris.map((uri) => (
                        <li key={uri} style={{ wordBreak: "break-all" }}>
                          <code className="dc-key-table__mono">{uri}</code>
                        </li>
                      ))}
                    </ul>
                  </div>
                  <div role="cell">
                    <span
                      className={`dc-status-chip dc-status-chip--${isRevoked ? "pending" : "active"}`}
                    >
                      {isRevoked ? "Revoked" : "Active"}
                    </span>
                  </div>
                  <div role="cell" className="dc-key-table__actions">
                    {!isRevoked ? (
                      <>
                        <button
                          type="button"
                          className="dc-btn dc-btn-ghost dc-btn-inline"
                          disabled={Boolean(rotateBusyId) || Boolean(revokeBusyId)}
                          onClick={async () => {
                            if (
                              !window.confirm(
                                `Rotate client_secret for “${a.name}”? The current secret will stop working immediately.`,
                              )
                            ) {
                              return;
                            }
                            setErr(null);
                            setRotateBusyId(a.id);
                            try {
                              const res = await rotateOAuthAppSecret(token, a.id);
                              setSecretByAppId((p) => ({
                                ...p,
                                [a.id]: res.client_secret,
                              }));
                              setRevealedId(a.id);
                              await refresh();
                            } catch (e) {
                              setErr(e);
                            } finally {
                              setRotateBusyId(null);
                            }
                          }}
                        >
                          {rotateBusyId === a.id ? "Rotating…" : "Rotate secret"}
                        </button>
                        <button
                          type="button"
                          className="dc-btn dc-btn-ghost dc-btn-inline"
                          disabled={Boolean(revokeBusyId) || Boolean(rotateBusyId)}
                          onClick={async () => {
                            if (
                              !window.confirm(
                                `Revoke application “${a.name}”? Existing client_secret will be rejected.`,
                              )
                            ) {
                              return;
                            }
                            setErr(null);
                            setRevokeBusyId(a.id);
                            try {
                              await revokeOAuthApp(token, a.id);
                              setSecretByAppId((p) => {
                                const n = { ...p };
                                delete n[a.id];
                                return n;
                              });
                              if (revealedId === a.id) setRevealedId(null);
                              await refresh();
                            } catch (e) {
                              setErr(e);
                            } finally {
                              setRevokeBusyId(null);
                            }
                          }}
                        >
                          {revokeBusyId === a.id ? "Revoking…" : "Revoke"}
                        </button>
                      </>
                    ) : (
                      <span className="dc-sub" style={{ fontSize: "0.75rem" }}>
                        Revoked {formatWhen(a.revoked_at)}
                      </span>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </section>

      <p className="dc-sub" style={{ marginTop: "1.25rem", marginBottom: 0 }}>
        <Link to="/app/settings">Back to settings</Link>
      </p>
    </div>
  );
}
