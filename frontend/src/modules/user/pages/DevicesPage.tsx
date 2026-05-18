import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import FingerprintJS from "@fingerprintjs/fingerprintjs";
import { ApiErrorDisplay } from "@/shared/components/ApiErrorDisplay";
import { deleteDevice, deviceRegister, getDevices } from "@/shared/api/fingerprint";
import { getAccessToken } from "@/shared/session";
import { readJwtSub } from "@/shared/jwt";
import type { DeviceOut, DeviceStatus } from "@/shared/api/types";

const APP_ID = import.meta.env.VITE_APP_ID ?? "authicer-web";
const SPA_DEVICE_KEY_ID = (import.meta.env.VITE_SPA_DEVICE_KEY_ID as string | undefined)?.trim() ?? "";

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

  const [devices, setDevices] = useState<DeviceOut[]>([]);

  const [registerBusy, setRegisterBusy] = useState(false);
  const [deleteBusyId, setDeleteBusyId] = useState<string | null>(null);
  const [okMsg, setOkMsg] = useState<string | null>(null);

  async function refresh(tokenOverride?: string) {
    const token = tokenOverride ?? accessToken;
    if (!token) return;
    setErr(null);
    setLoading(true);
    try {
      const devicesRes = await getDevices(token);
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
      <p className="dc-sub">
        Register this browser using your fingerprint. Registration uses the built-in SPA key only.
      </p>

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
        {!SPA_DEVICE_KEY_ID ? (
          <p className="dc-sub" style={{ marginTop: "0.5rem", marginBottom: "0.75rem", color: "#b54708" }}>
            Missing `VITE_SPA_DEVICE_KEY_ID` in frontend env.
          </p>
        ) : null}

        <button
          type="button"
          className="dc-btn dc-btn-primary"
          disabled={registerBusy || loading || !SPA_DEVICE_KEY_ID || !userId}
          onClick={async () => {
            if (!userId) {
              setErr(new Error("Missing user id in access token."));
              return;
            }
            if (!SPA_DEVICE_KEY_ID) {
              setErr(new Error("Missing VITE_SPA_DEVICE_KEY_ID."));
              return;
            }
            setErr(null);
            setOkMsg(null);
            setRegisterBusy(true);
            try {
              const fp = await FingerprintJS.load();
              const result = await fp.get();
              const fingerprint = result.visitorId;

              const reg = await deviceRegister(
                {
                  user_id: userId,
                  app_id: APP_ID,
                  fingerprint,
                  key_id: SPA_DEVICE_KEY_ID,
                },
                accessToken,
              );

              if (!reg.device_id) {
                throw new Error("Server did not return device_id.");
              }

              setOkMsg("Device registered.");
              await refresh();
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
