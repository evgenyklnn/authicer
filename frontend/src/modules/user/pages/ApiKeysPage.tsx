import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { ApiErrorDisplay } from "@/shared/components/ApiErrorDisplay";
import { createApiKey, deleteApiKey, getApiKeys } from "@/shared/api/keys";
import { getAccessToken } from "@/shared/session";
import type { ApiKeyOut } from "@/shared/api/types";
import { maskApiKeyDisplay, parseCompositeApiKey } from "@/shared/apiKeyFormat";

function formatWhen(iso: string | null) {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString();
}

export function ApiKeysPage() {
  const token = getAccessToken();
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState<unknown>(null);
  const [keys, setKeys] = useState<ApiKeyOut[]>([]);
  const [name, setName] = useState("");
  const [createBusy, setCreateBusy] = useState(false);
  const [deleteBusyId, setDeleteBusyId] = useState<string | null>(null);
  /** Full key string only kept client-side for keys created in this session */
  const [fullKeyById, setFullKeyById] = useState<Record<string, string>>({});
  const [revealedId, setRevealedId] = useState<string | null>(null);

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
      <p className="dc-sub">Create and manage keys for API access. Format: name, public id, and secret (hex), separated by underscores.</p>

      {err ? <ApiErrorDisplay error={err} /> : null}

      <div className="dc-key-actions">
        <input
          className="dc-input"
          style={{ width: "auto", flex: "1 1 220px", minWidth: 0 }}
          placeholder="Key name (letters, digits, hyphen; no underscores)"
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
            try {
              const created = await createApiKey(token, { name: trimmed });
              const full = created.api_key;
              const { publicId } = parseCompositeApiKey(full);
              setName("");
              const listRes = await getApiKeys(token);
              const list = listRes.keys ?? [];
              setKeys(list);
              const row = list.find((k) => k.public_id === publicId);
              if (row) {
                setFullKeyById((p) => ({ ...p, [row.id]: full }));
                setRevealedId(row.id);
              }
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
            <div role="columnheader">API key</div>
            <div role="columnheader">Created</div>
            <div role="columnheader">Last used</div>
            <div role="columnheader" aria-label="Actions" />
          </div>
          {rows.map((k) => {
            const full = fullKeyById[k.id];
            const masked = maskApiKeyDisplay(k.name, k.public_id, k.secret_hint);
            const showFull = revealedId === k.id && Boolean(full);
            return (
              <div className="dc-key-table__row" role="row" key={k.id}>
                <div role="cell" className="dc-key-table__name">
                  {k.name}
                </div>
                <div role="cell" className="dc-key-table__name" style={{ minWidth: 0 }}>
                  <code className="dc-key-table__mono" style={{ wordBreak: "break-all" }}>
                    {showFull ? full : masked}
                  </code>
                  {full ? (
                    <div style={{ marginTop: "0.35rem" }}>
                      <button
                        type="button"
                        className="dc-btn dc-btn-ghost dc-btn-inline"
                        onClick={() => setRevealedId((id) => (id === k.id ? null : k.id))}
                      >
                        {revealedId === k.id ? "Mask" : "Reveal"}
                      </button>
                      {showFull ? (
                        <button
                          type="button"
                          className="dc-btn dc-btn-ghost dc-btn-inline"
                          onClick={() => void navigator.clipboard.writeText(full)}
                        >
                          Copy
                        </button>
                      ) : null}
                    </div>
                  ) : (
                    <p className="dc-sub" style={{ margin: "0.35rem 0 0", fontSize: "0.8rem" }}>
                      Full secret is not stored; only keys created here in this session can be revealed.
                    </p>
                  )}
                </div>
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
                        setFullKeyById((p) => {
                          const n = { ...p };
                          delete n[k.id];
                          return n;
                        });
                        if (revealedId === k.id) setRevealedId(null);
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
            );
          })}
        </div>
      )}

      <p className="dc-sub" style={{ marginTop: "1.25rem", marginBottom: 0 }}>
        <Link to="/app/settings">Back to settings</Link>
      </p>
    </div>
  );
}
