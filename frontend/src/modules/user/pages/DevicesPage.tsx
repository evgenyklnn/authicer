import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import FingerprintJS from "@fingerprintjs/fingerprintjs";
import * as ed from "@noble/ed25519";
import { ApiErrorDisplay } from "@/shared/components/ApiErrorDisplay";
import { getApiKeys } from "@/shared/api/keys";
import { deleteDevice, deviceRegister, deviceVerify, getDevices } from "@/shared/api/fingerprint";
import { getAccessToken, setAccessToken } from "@/shared/session";
import { readJwtSub } from "@/shared/jwt";
import type { ApiKeyOut, DeviceOut, DeviceStatus } from "@/shared/api/types";

const APP_ID = import.meta.env.VITE_APP_ID ?? "authicer-web";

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

function formatWhen(iso: string | null) {
  if (!iso) return "-";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString();
}

function shortHash(value: string) {
  if (value.length <= 20) return value;
  return `${value.slice(0, 12)}...${value.slice(-6)}`;
}

const DEVICE_STATUS_LABELS: Record<DeviceStatus, string> = {
  ACTIVE: "Active",
  PENDING: "Pending confirmation",
};

export function DevicesPage() {
  const accessToken = getAccessToken();
  const userId = useMemo(() => (accessToken ? readJwtSub(accessToken) : null), [accessToken]);

  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState<unknown>(null);

  const [keys, setKeys] = useState<ApiKeyOut[]>([]);
  const [devices, setDevices] = useState<DeviceOut[]>([]);

  const [selectedKeyId, setSelectedKeyId] = useState<string>("");
  const [secretKey, setSecretKey] = useState("");

  const [registerBusy, setRegisterBusy] = useState(false);
  const [deleteBusyId, setDeleteBusyId] = useState<string | null>(null);
  const [okMsg, setOkMsg] = useState<string | null>(null);

  async function refresh(tokenOverride?: string) {
    const token = tokenOverride ?? accessToken;
    if (!token) return;
    setErr(null);
    setLoading(true);
    try {
      const [keysRes, devicesRes] = await Promise.all([getApiKeys(token), getDevices(token)]);
      setKeys(keysRes.keys ?? []);
      setSelectedKeyId((prev) => prev || keysRes.keys?.[0]?.id || "");
      setDevices(devicesRes.devices ?? []);
    } catch (e) {
      setErr(e);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    if (!accessToken) return;
    let cancelled = false;
    (async () => {
      if (cancelled) return;
      await refresh();
    })();
    return () => {
      cancelled = true;
    };
  }, [accessToken]);

  const rows = useMemo(() => {
    return [...devices].sort((a, b) => (a.created_at < b.created_at ? 1 : -1));
  }, [devices]);

  if (!accessToken) return null;

  return (
    <div className="dc-card">
      <h1>Devices</h1>
      <p className="dc-sub">Register this browser as a trusted device using fingerprint and API key signature.</p>

      {err ? <ApiErrorDisplay error={err} /> : null}
      {okMsg ? (
        <p
          className="dc-alert"
          role="status"
          style={{ borderColor: "rgba(5, 120, 80, 0.35)", background: "rgba(5, 120, 80, 0.08)", color: "#0d4a3a" }}
        >
          {okMsg}
        </p>
      ) : null}

      <section className="dc-settings-section" aria-labelledby="device-register-heading">
        <h2 id="device-register-heading" className="dc-settings-h2">
          Register device
        </h2>

        <div className="dc-field">
          <label htmlFor="device-key">Key</label>
          <select
            id="device-key"
            className="dc-input"
            value={selectedKeyId}
            onChange={(e) => setSelectedKeyId(e.target.value)}
            disabled={registerBusy || loading}
          >
            {(keys ?? []).map((k) => (
              <option key={k.id} value={k.id}>
                {k.name}
              </option>
            ))}
          </select>
          <p className="dc-sub" style={{ marginTop: "0.5rem", marginBottom: 0 }}>
            Pick which API key should be associated with this device.
          </p>
        </div>

        <div className="dc-field">
          <label htmlFor="device-secret">Secret key (base64 seed)</label>
          <input
            id="device-secret"
            className="dc-input"
            value={secretKey}
            onChange={(e) => setSecretKey(e.target.value)}
            disabled={registerBusy || loading}
            placeholder="Paste secret_key from key creation"
            autoComplete="off"
          />
          <p className="dc-sub" style={{ marginTop: "0.5rem", marginBottom: 0 }}>
            Needed to sign the server challenge. We do not store it.
          </p>
        </div>

        <button
          type="button"
          className="dc-btn dc-btn-primary"
          disabled={registerBusy || loading || !selectedKeyId || !secretKey.trim() || !userId}
          onClick={async () => {
            if (!userId) {
              setErr(new Error("Missing user id in access token."));
              return;
            }
            setErr(null);
            setOkMsg(null);
            setRegisterBusy(true);
            try {
              const fp = await FingerprintJS.load();
              const result = await fp.get();
              const fingerprint = result.visitorId;

              const reg = await deviceRegister({
                user_id: userId,
                app_id: APP_ID,
                fingerprint,
                key_id: selectedKeyId,
              });

              if (!reg.device_id || !reg.challenge) {
                throw new Error("Server did not return device_id/challenge.");
              }

              await refresh();

              const seed = base64ToBytes(secretKey.trim());
              const challenge = base64UrlToBytes(reg.challenge);
              const signatureBytes = await ed.signAsync(challenge, seed);
              const signature = bytesToBase64Url(signatureBytes);

              const ver = await deviceVerify({ device_id: String(reg.device_id), signature });
              if (!ver.token) throw new Error("Server did not return token.");

              setAccessToken(ver.token);
              setOkMsg("Device registered and verified.");
              await refresh(ver.token);
            } catch (e) {
              setErr(e);
            } finally {
              setRegisterBusy(false);
            }
          }}
        >
          {registerBusy ? "Registering..." : "Register device"}
        </button>
      </section>

      <section className="dc-settings-section" aria-labelledby="devices-list-heading">
        <h2 id="devices-list-heading" className="dc-settings-h2">
          Your devices
        </h2>

        {loading ? (
          <p className="dc-sub">Loading...</p>
        ) : rows.length === 0 ? (
          <p className="dc-sub">No devices yet.</p>
        ) : (
          <div className="dc-key-table" role="table" aria-label="Devices list">
            <div className="dc-key-table__head" role="row">
              <div role="columnheader">Status</div>
              <div role="columnheader">Fingerprint hash</div>
              <div role="columnheader">Created</div>
              <div role="columnheader">Last used</div>
              <div role="columnheader" aria-label="Actions" />
            </div>
            {rows.map((d) => (
              <div className="dc-key-table__row" role="row" key={d.id}>
                <div role="cell" className="dc-key-table__name">
                  <div className="dc-device-status">
                    <span className={`dc-status-chip dc-status-chip--${d.status.toLowerCase()}`}>
                      {DEVICE_STATUS_LABELS[d.status] ?? d.status}
                    </span>
                    {d.status === "PENDING" && d.pending_expires_at ? (
                      <span className="dc-device-status__meta">Expires {formatWhen(d.pending_expires_at)}</span>
                    ) : null}
                  </div>
                </div>
                <div role="cell" title={d.fingerprint_hash}>
                  <code className="dc-key-table__mono">{shortHash(d.fingerprint_hash)}</code>
                </div>
                <div role="cell">{formatWhen(d.created_at)}</div>
                <div role="cell">{formatWhen(d.last_used)}</div>
                <div role="cell" className="dc-key-table__actions">
                  <button
                    type="button"
                    className="dc-btn dc-btn-ghost dc-btn-inline"
                    disabled={Boolean(deleteBusyId) || registerBusy}
                    onClick={async () => {
                      if (!window.confirm("Delete this device?")) return;
                      setErr(null);
                      setDeleteBusyId(d.id);
                      try {
                        await deleteDevice(accessToken, d.id);
                        await refresh();
                      } catch (e) {
                        setErr(e);
                      } finally {
                        setDeleteBusyId(null);
                      }
                    }}
                  >
                    {deleteBusyId === d.id ? "Deleting..." : "Delete"}
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      <p className="dc-sub" style={{ marginTop: "1.25rem", marginBottom: 0 }}>
        <Link to="/app/settings">Back to settings</Link>
      </p>
    </div>
  );
}
