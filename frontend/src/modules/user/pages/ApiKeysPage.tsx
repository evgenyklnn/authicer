import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { ApiErrorDisplay } from "@/shared/components/ApiErrorDisplay";
import { createApiKey, deleteApiKey, getApiKeys } from "@/shared/api/keys";
import { getAccessToken } from "@/shared/session";
import type { ApiKeyOut } from "@/shared/api/types";

function formatWhen(iso: string | null) {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString();
}

function shortKey(s: string) {
  if (s.length <= 18) return s;
  return `${s.slice(0, 10)}…${s.slice(-6)}`;
}

export function ApiKeysPage() {
  const token = getAccessToken();
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState<unknown>(null);
  const [keys, setKeys] = useState<ApiKeyOut[]>([]);
  const [name, setName] = useState("");
  const [createBusy, setCreateBusy] = useState(false);
  const [deleteBusyId, setDeleteBusyId] = useState<string | null>(null);
  const [secretKey, setSecretKey] = useState<string | null>(null);
  const [publicKeyModal, setPublicKeyModal] = useState<{ name: string; publicKey: string } | null>(null);

  useEffect(() => {
    if (!publicKeyModal) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") setPublicKeyModal(null);
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [publicKeyModal]);

  async function refresh() {
    if (!token) return;
    setErr(null);
    setLoading(true);
    try {
      const res = await getApiKeys(token);
      setKeys(res.keys ?? []);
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
    return [...keys].sort((a, b) => (a.created_at < b.created_at ? 1 : -1));
  }, [keys]);

  if (!token) return null;

  return (
    <div className="dc-card">
      <h1>API keys</h1>
      <p className="dc-sub">Create and manage keys for API access.</p>

      {err ? <ApiErrorDisplay error={err} /> : null}

      {secretKey ? (
        <div className="dc-alert" role="status" style={{ borderColor: "rgba(5, 120, 80, 0.35)", background: "rgba(5, 120, 80, 0.08)", color: "#0d4a3a" }}>
          <div style={{ fontWeight: 800, marginBottom: "0.35rem" }}>Secret key (showing once)</div>
          <div className="dc-muted" style={{ fontSize: "0.85rem", marginBottom: "0.5rem" }}>
            Copy and store it securely. You won’t be able to see it again.
          </div>
          <div style={{ display: "flex", gap: "0.6rem", alignItems: "center", flexWrap: "wrap" }}>
            <code style={{ fontFamily: "ui-monospace, monospace", wordBreak: "break-all" }}>{secretKey}</code>
            <button
              type="button"
              className="dc-btn dc-btn-ghost dc-btn-inline"
              onClick={() => void navigator.clipboard.writeText(secretKey)}
            >
              Copy
            </button>
            <button type="button" className="dc-btn dc-btn-ghost dc-btn-inline" onClick={() => setSecretKey(null)}>
              Hide
            </button>
          </div>
        </div>
      ) : null}

      <div className="dc-key-actions">
        <input
          className="dc-input"
          style={{ width: "auto", flex: "1 1 220px", minWidth: 0 }}
          placeholder="Key name (e.g. laptop, ci, integration)"
          value={name}
          onChange={(e) => setName(e.target.value)}
          disabled={createBusy || loading}
        />
        <button
          type="button"
          className="dc-btn dc-btn-primary dc-btn-inline"
          disabled={createBusy || loading || !name.trim()}
          onClick={async () => {
            const trimmed = name.trim();
            if (!trimmed) return;
            setErr(null);
            setCreateBusy(true);
            setSecretKey(null);
            try {
              const res = await createApiKey(token, { name: trimmed });
              setSecretKey(res.secret_key);
              setName("");
              await refresh();
            } catch (e) {
              setErr(e);
            } finally {
              setCreateBusy(false);
            }
          }}
        >
          {createBusy ? "Creating…" : "Add key"}
        </button>
      </div>

      {loading ? (
        <p className="dc-sub">Loading…</p>
      ) : rows.length === 0 ? (
        <p className="dc-sub">No keys yet.</p>
      ) : (
        <div className="dc-key-table" role="table" aria-label="API keys list">
          <div className="dc-key-table__head" role="row">
            <div role="columnheader">Name</div>
            <div role="columnheader">Public key</div>
            <div role="columnheader">Created</div>
            <div role="columnheader">Last used</div>
            <div role="columnheader" aria-label="Actions" />
          </div>
          {rows.map((k) => (
            <div className="dc-key-table__row" role="row" key={k.id}>
              <div role="cell" className="dc-key-table__name">
                {k.name}
              </div>
              <button
                type="button"
                className="dc-key-table__pub-btn"
                title="Click to view full public key"
                onClick={() => setPublicKeyModal({ name: k.name, publicKey: k.public_key })}
              >
                <code className="dc-key-table__mono">{shortKey(k.public_key)}</code>
              </button>
              <div role="cell">{formatWhen(k.created_at)}</div>
              <div role="cell">{formatWhen(k.last_used_at)}</div>
              <div role="cell" className="dc-key-table__actions">
                <button
                  type="button"
                  className="dc-btn dc-btn-ghost dc-btn-inline"
                  disabled={Boolean(deleteBusyId) || createBusy}
                  onClick={async () => {
                    if (!window.confirm(`Delete key “${k.name}”?`)) return;
                    setErr(null);
                    setDeleteBusyId(k.id);
                    try {
                      await deleteApiKey(token, k.id);
                      await refresh();
                    } catch (e) {
                      setErr(e);
                    } finally {
                      setDeleteBusyId(null);
                    }
                  }}
                >
                  {deleteBusyId === k.id ? "Deleting…" : "Delete"}
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      {publicKeyModal ? (
        <div
          className="dc-modal"
          role="dialog"
          aria-modal="true"
          aria-label={`Public key for ${publicKeyModal.name}`}
          onClick={(e) => {
            if (e.target === e.currentTarget) setPublicKeyModal(null);
          }}
        >
          <div className="dc-modal__panel">
            <div className="dc-modal__head">
              <div className="dc-modal__title">Public key</div>
              <button type="button" className="dc-btn dc-btn-ghost dc-btn-inline" onClick={() => setPublicKeyModal(null)}>
                Close
              </button>
            </div>
            <div className="dc-sub" style={{ margin: "0 0 0.75rem" }}>
              {publicKeyModal.name}
            </div>
            <pre className="dc-modal__code">{publicKeyModal.publicKey}</pre>
            <div className="dc-modal__actions">
              <button
                type="button"
                className="dc-btn dc-btn-primary dc-btn-inline"
                onClick={() => void navigator.clipboard.writeText(publicKeyModal.publicKey)}
              >
                Copy
              </button>
              <button type="button" className="dc-btn dc-btn-ghost dc-btn-inline" onClick={() => setPublicKeyModal(null)}>
                Done
              </button>
            </div>
          </div>
        </div>
      ) : null}

      <p className="dc-sub" style={{ marginTop: "1.25rem", marginBottom: 0 }}>
        <Link to="/app/settings">Back to settings</Link>
      </p>
    </div>
  );
}

