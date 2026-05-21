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

function downloadAuthicerJs(key: ApiKeyOut, fullApiKey: string) {
  const scriptContent = `(function(global) {
  const API_KEY = "${fullApiKey}";
  const API_KEY_ID = "${key.id}";
  const APP_ID = "${key.name}";
  const DEVICE_CHALLENGE_URL = "http://localhost/api/v1/auth/device-challenge";
  const DEVICE_REGISTER_URL = "http://localhost/api/v1/auth/device-register";

  function loadFingerprintJS() {
    return new Promise((resolve, reject) => {
      if (window.FingerprintJS) return resolve(window.FingerprintJS);
      const script = document.createElement('script');
      script.src = 'https://cdn.jsdelivr.net/npm/@fingerprintjs/fingerprintjs@3/dist/fp.min.js';
      script.onload = () => resolve(window.FingerprintJS);
      script.onerror = () => reject(new Error('Failed to load FingerprintJS'));
      document.head.appendChild(script);
    });
  }

  async function getClientIp() {
    try {
      const response = await fetch("https://api.ipify.org?format=json");
      const data = await response.json();
      return data.ip;
    } catch {
      return "";
    }
  }

  async function collectAndSend(options = {}) {
    const { onSuccess, onError } = options;
    try {
      const FingerprintJS = await loadFingerprintJS();
      const fp = await FingerprintJS.load();
      const fingerprint = (await fp.get()).visitorId;
      const ip = await getClientIp();

      const response = await fetch(DEVICE_CHALLENGE_URL, {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-Api-Key": API_KEY },
        body: JSON.stringify({
          app_id: APP_ID,
          email: "empty",
          fingerprint: fingerprint,
          ip_address: ip
        })
      });

      const data = await response.json();
      if (!response.ok) throw new Error(data.message || \`HTTP \${response.status}\`);
      if (onSuccess) onSuccess(data);
      else console.log("Device challenge success:", data);
    } catch (err) {
      if (onError) onError(err);
      else console.error("Device challenge error:", err);
    }
  }

  async function deviceRegister({ userId, onSuccess, onError }) {
    if (!userId || !userId.trim()) {
      const err = new Error('userId is required');
      if (onError) onError(err); else console.error(err);
      return;
    }

    try {
      const FingerprintJS = await loadFingerprintJS();
      const fp = await FingerprintJS.load();
      const fingerprint = (await fp.get()).visitorId;
      const ip = await getClientIp();
      const response = await fetch(DEVICE_REGISTER_URL, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-Api-Key': API_KEY },
        body: JSON.stringify({
          user_id: userId.trim(),
          app_id: APP_ID,
          fingerprint: fingerprint,
          key_id: API_KEY_ID,
          ip_address: ip,
        }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.message || \`HTTP \${response.status}\`);
      if (onSuccess) onSuccess(data);
      else console.log('Device registration success:', data);
    } catch (err) {
      if (onError) onError(err);
      else console.error('Device registration error:', err);
    }
  }

  global.deviceLogin = function(onSuccess, onError) {
    collectAndSend({ onSuccess, onError });
  };
  global.deviceRegister = deviceRegister;
})(window);`;

  const blob = new Blob([scriptContent], { type: "application/javascript" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = "authicer.js";
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}

export function ApiKeysPage() {
  const token = getAccessToken();
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState<unknown>(null);
  const [keys, setKeys] = useState<ApiKeyOut[]>([]);
  const [name, setName] = useState("");
  const [createBusy, setCreateBusy] = useState(false);
  const [deleteBusyId, setDeleteBusyId] = useState<string | null>(null);
  const [fullKeyById, setFullKeyById] = useState<Record<string, string>>({});
  const [revealedId, setRevealedId] = useState<string | null>(null);

  // Загружаем сохранённые полные ключи из localStorage при старте
  useEffect(() => {
    const saved = localStorage.getItem("fullApiKeys");
    if (saved) {
      try {
        const parsed = JSON.parse(saved);
        setFullKeyById(parsed);
      } catch {}
    }
  }, []);

  // Сохраняем полные ключи в localStorage при изменении
  useEffect(() => {
    localStorage.setItem("fullApiKeys", JSON.stringify(fullKeyById));
  }, [fullKeyById]);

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
      <p className="dc-sub">
        Create and manage keys for API access. Format: name, public id, and secret (hex), separated by underscores.
      </p>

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
                setFullKeyById((prev) => ({ ...prev, [row.id]: full }));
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
            <div role="columnheader">Actions</div>
            <div role="columnheader" aria-label="Load script" />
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
                  <div style={{ marginTop: "0.5rem" }}>
                    <div style={{ display: "flex", alignItems: "center", gap: "0.5rem", flexWrap: "wrap" }}>
                      <span style={{ fontSize: "0.85rem" }}>Id:</span>
                      <code style={{ fontSize: "0.85rem", wordBreak: "break-all" }}>{k.id}</code>
                      <button
                        type="button"
                        className="dc-btn dc-btn-ghost dc-btn-inline"
                        onClick={() => void navigator.clipboard.writeText(k.id)}
                      >
                        Copy ID
                      </button>
                    </div>
                  </div>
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
                          Copy full key
                        </button>
                      ) : null}
                    </div>
                  ) : (
                    <p className="dc-sub" style={{ margin: "0.35rem 0 0", fontSize: "0.8rem" }}>
                      Full key not available in storage (maybe created before). Create a new key.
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
                        setFullKeyById((prev) => {
                          const n = { ...prev };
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
                <div role="cell">
                  <button
                    type="button"
                    className="dc-btn dc-btn-primary dc-btn-inline"
                    onClick={() => {
                      if (!full) {
                        alert("Полный ключ не найден. Создайте новый ключ.");
                        return;
                      }
                      downloadAuthicerJs(k, full);
                    }}
                  >
                    Load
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
      
      <div className="dc-info-box" style={{ marginTop: '1.5rem', marginBottom: '1rem', padding: '1rem', background: '#f0f7ff', borderRadius: '8px', borderLeft: '4px solid #0066cc' }}>
        <h3 style={{ marginTop: 0, marginBottom: '0.5rem' }}> Интеграция входа через устройство</h3>
        <ol style={{ margin: 0, paddingLeft: '1.5rem' }}>
          <li>Для нужного API‑ключа нажмите <strong>Load</strong> – скачается файл <code>authicer.js</code>.</li>
          <li>Подключите скрипт на ваш сайт: <code>&lt;script src="authicer.js"&gt;&lt;/script&gt;</code>.</li>
          <li>Добавьте кнопку входа, вызывающую <code>deviceLogin(onSuccess, onError)</code>.</li>
          <li>
            В обработчике <code>onError</code> проверьте, содержит ли ошибка статус <strong>404</strong>.
            Если да – после успешной аутентификации пользователя в вашей системе получите его <code>user_id</code> и зарегистрируйте устройство:
            <pre style={{ background: '#eef', padding: '0.5rem', borderRadius: '4px', margin: '0.5rem 0' }}>
        {`// Получите userId после входа пользователя (например, из вашей сессии/токена)
  const userId = getCurrentUserId(); 
  deviceRegister({ userId, 
    onSuccess: (registerData) => {
      // Устройство зарегистрировано. Теперь можно повторно вызвать deviceLogin
      // (или просто показать сообщение об успехе)
    },
    onError: console.error 
  });`}
            </pre>
          </li>
          <li>При успешном <code>deviceLogin</code> в объекте <code>data</code> вернётся поле <code>device_id</code> – оно будет равно <strong>тому же <code>user_id</code></strong>, который вы передали при регистрации.</li>
        </ol>
      </div>
    </div>
  );
}