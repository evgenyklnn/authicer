import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import {
  banAdminUser,
  changeAdminUserRole,
  deleteAdminUser,
  getAdminIncidents,
  getAdminIpLocations,
  getAdminUsers,
  revokeAdminUserSessions,
  unbanAdminUser,
  getAdminApiKeys,
  deleteAdminApiKey,
} from "@/shared/api/admin";
import { ApiErrorDisplay } from "@/shared/components/ApiErrorDisplay";
import { getAccessToken } from "@/shared/session";
import type {
  AdminIncidentOut,
  AdminIpLocationOut,
  AdminUserOut,
  AdminApiKeyOut,
} from "@/shared/api/types";

function maskHash(value?: string | null) {
  if (!value) return "Unavailable";
  const visible = Math.max(1, Math.floor(value.length / 2));
  return `${value.slice(0, visible)}${"*".repeat(value.length - visible)}`;
}

function shortId(value: string) {
  if (value.length <= 18) return value;
  return `${value.slice(0, 8)}...${value.slice(-6)}`;
}

function maskApiKey(key: string) {
  if (key.length <= 12) return "*".repeat(key.length);
  return `${key.slice(0, 8)}...${key.slice(-4)}`;
}

const FALLBACK_LATITUDE = -8;
const FALLBACK_LONGITUDE = -140;

function formatWhen(value?: string | null) {
  if (!value) return "Never";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "Unknown";
  return new Intl.DateTimeFormat(undefined, {
    year: "numeric",
    month: "short",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  }).format(date);
}

function formatCoordinates(latitude: number | null, longitude: number | null) {
  if (latitude == null || longitude == null) return "Coordinates unavailable";
  const ns = latitude >= 0 ? "N" : "S";
  const ew = longitude >= 0 ? "E" : "W";
  return `${Math.abs(latitude).toFixed(2)}° ${ns}, ${Math.abs(longitude).toFixed(2)}° ${ew}`;
}

function isLocationRenderable(location: AdminIpLocationOut) {
  return location.latitude != null && location.longitude != null;
}

function prettyIncidentType(value: string) {
  return value.replaceAll("_", " ");
}

function serializeDetails(value: Record<string, unknown> | string | null) {
  if (value == null) return "No details";
  if (typeof value === "string") return value;
  try {
    return JSON.stringify(value, null, 2);
  } catch {
    return "Unable to render details";
  }
}

export function UsersPage() {
  const token = getAccessToken();
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState<unknown>(null);
  const [okMsg, setOkMsg] = useState<string | null>(null);
  const [users, setUsers] = useState<AdminUserOut[]>([]);
  const [locations, setLocations] = useState<AdminIpLocationOut[]>([]);
  const [incidents, setIncidents] = useState<AdminIncidentOut[]>([]);
  const [incidentTypeFilter, setIncidentTypeFilter] = useState("");
  const [incidentLevelFilter, setIncidentLevelFilter] = useState("");
  const [incidentLimit, setIncidentLimit] = useState("100");
  const [selectedLocationId, setSelectedLocationId] = useState<string | null>(null);
  const [actionBusyId, setActionBusyId] = useState<string | null>(null);
  const [selectedUser, setSelectedUser] = useState<AdminUserOut | null>(null);
  const [selectedIncident, setSelectedIncident] = useState<AdminIncidentOut | null>(null);
  const [banReason, setBanReason] = useState("");
  const [banDuration, setBanDuration] = useState("60");

  const [viewMode, setViewMode] = useState<"users" | "keys">("users");
  const [apiKeys, setApiKeys] = useState<AdminApiKeyOut[]>([]);
  const [actionBusyKeyId, setActionBusyKeyId] = useState<string | null>(null);

  async function refresh() {
    if (!token) {
      setLoading(false);
      return;
    }
    setErr(null);
    setLoading(true);
    try {
      const parsedIncidentLimit = Number.parseInt(incidentLimit, 10);
      const [usersRes, locationsRes, incidentsRes, keysRes] = await Promise.allSettled([
        getAdminUsers(token),
        getAdminIpLocations(token),
        getAdminIncidents(token, {
          incident_type: incidentTypeFilter || undefined,
          notification_type: incidentLevelFilter || undefined,
          limit: Number.isNaN(parsedIncidentLimit) ? 100 : parsedIncidentLimit,
        }),
        getAdminApiKeys(token),
      ]);

      if (usersRes.status === "fulfilled") {
        setUsers(usersRes.value.users ?? []);
      } else {
        console.error("Failed to load users", usersRes.reason);
        setUsers([]);
        setErr(usersRes.reason);
      }

      if (locationsRes.status === "fulfilled") {
        setLocations(locationsRes.value.locations ?? []);
      } else {
        console.error("Failed to load locations", locationsRes.reason);
        setLocations([]);
      }

      if (incidentsRes.status === "fulfilled") {
        setIncidents(incidentsRes.value.incidents ?? []);
      } else {
        console.error("Failed to load incidents", incidentsRes.reason);
        setIncidents([]);
      }

      if (keysRes.status === "fulfilled") {
        setApiKeys(keysRes.value.api_keys ?? []);
      } else {
        console.error("Failed to load api keys", keysRes.reason);
        setApiKeys([]);
      }
    } catch (e) {
      setErr(e);
      setUsers([]);
      setLocations([]);
      setIncidents([]);
      setApiKeys([]);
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
  }, [incidentLevelFilter, incidentLimit, incidentTypeFilter, token]);

  const rows = useMemo(() => {
    return [...users].sort((a, b) => a.email.localeCompare(b.email));
  }, [users]);

  const sortedApiKeys = useMemo(() => {
    return [...apiKeys].sort((a, b) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime());
  }, [apiKeys]);

  const sortedLocations = useMemo(() => {
    return [...locations].sort((a, b) => {
      const countryA = a.country ?? "";
      const countryB = b.country ?? "";
      if (countryA !== countryB) return countryA.localeCompare(countryB);
      return a.email.localeCompare(b.email);
    });
  }, [locations]);

  const mapLocations = useMemo(() => {
    return sortedLocations.filter(isLocationRenderable);
  }, [sortedLocations]);

  const selectedLocation = useMemo(() => {
    return sortedLocations.find((location) => location.id === selectedLocationId) ?? null;
  }, [selectedLocationId, sortedLocations]);

  const selectedMapSrc = useMemo(() => {
    if (!selectedLocation) return null;
    const latitude = selectedLocation.latitude ?? FALLBACK_LATITUDE;
    const longitude = selectedLocation.longitude ?? FALLBACK_LONGITUDE;
    const delta = 0.18;
    const left = longitude - delta;
    const right = longitude + delta;
    const top = latitude + delta;
    const bottom = latitude - delta;
    const marker = `${latitude},${longitude}`;
    return `https://www.openstreetmap.org/export/embed.html?bbox=${left}%2C${bottom}%2C${right}%2C${top}&layer=mapnik&marker=${marker}`;
  }, [selectedLocation]);

  const selectedIsAdmin = selectedUser?.role === "admin";
  const selectedActionBusy = actionBusyId === selectedUser?.id;

  const uniqueIncidentTypes = useMemo(() => {
    return [...new Set(incidents.map((incident) => incident.incident_type))].sort();
  }, [incidents]);

  useEffect(() => {
    if (!selectedUser) return;
    setBanReason("");
    setBanDuration("60");
  }, [selectedUser]);

  useEffect(() => {
    if (sortedLocations.length === 0) {
      setSelectedLocationId(null);
      return;
    }
    if (!selectedLocationId || !sortedLocations.some((location) => location.id === selectedLocationId)) {
      setSelectedLocationId(sortedLocations[0].id);
    }
  }, [selectedLocationId, sortedLocations]);

  const handleDeleteApiKey = async (keyId: string, keyName: string) => {
    if (!token) return;
    if (!window.confirm(`Delete API key "${keyName}"? This action cannot be undone.`)) return;
    setErr(null);
    setOkMsg(null);
    setActionBusyKeyId(keyId);
    try {
      await deleteAdminApiKey(token, keyId);
      setOkMsg(`API key "${keyName}" deleted.`);
      await refresh();
    } catch (e) {
      setErr(e);
    } finally {
      setActionBusyKeyId(null);
    }
  };

  return (
    <div className="dc-card">
      <h1>Admin panel</h1>
      <p className="dc-sub">Administrative overview of user access, latest sign-ins, account status, and saved login IPs.</p>

      {!token ? (
        <p className="dc-alert" role="status">
          Sign in first to use this page.
        </p>
      ) : null}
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

      {loading ? (
        <p className="dc-sub">Loading...</p>
      ) : !token ? null : err ? null : rows.length === 0 && apiKeys.length === 0 ? (
        <p className="dc-sub">No data found.</p>
      ) : (
        <>
          <section className="dc-admin-map">
            <div className="dc-admin-map__hero">
              <div>
                <span className="dc-hero-eyebrow">Administrative panel</span>
                <h2 className="dc-settings-h2 dc-admin-map__title">Last login location</h2>
                <p className="dc-sub dc-admin-map__sub">
                  Review the latest saved login IP for the selected account and compare it with user status and last sign-in activity.
                </p>
              </div>
              <div className="dc-admin-map__stats">
                <div className="dc-admin-map__stat">
                  <span className="dc-admin-map__stat-label">Tracked IPs</span>
                  <strong>{locations.length}</strong>
                </div>
                <div className="dc-admin-map__stat">
                  <span className="dc-admin-map__stat-label">Mapped</span>
                  <strong>{mapLocations.length}</strong>
                </div>
                <div className="dc-admin-map__stat">
                  <span className="dc-admin-map__stat-label">Countries</span>
                  <strong>{new Set(locations.map((location) => location.country).filter(Boolean)).size}</strong>
                </div>
              </div>
            </div>

            <div className="dc-admin-map__layout">
              <div className="dc-admin-map__canvas">
                <div className="dc-location-map-wrap dc-admin-map__frame-wrap" aria-live="polite">
                  {selectedMapSrc ? (
                    <iframe
                      title={selectedLocation ? `Map for ${selectedLocation.ip}` : "IP location map"}
                      src={selectedMapSrc}
                      className="dc-location-map dc-admin-map__frame"
                      loading="lazy"
                      referrerPolicy="no-referrer-when-downgrade"
                    />
                  ) : (
                    <div className="dc-admin-map__empty">
                      <p className="dc-sub" style={{ marginBottom: 0 }}>
                        Choose an IP to preview it on the map.
                      </p>
                    </div>
                  )}
                </div>
              </div>

              <div className="dc-admin-map__sidebar">
                <label className="dc-field" style={{ marginBottom: "0.75rem" }}>
                  <span>Choose IP</span>
                  <select
                    className="dc-input"
                    value={selectedLocationId ?? ""}
                    onChange={(e) => setSelectedLocationId(e.target.value)}
                    disabled={sortedLocations.length === 0}
                  >
                    {sortedLocations.map((location) => (
                      <option key={location.id} value={location.id}>
                        {location.email} - {location.ip}
                      </option>
                    ))}
                  </select>
                </label>

                {selectedLocation ? (
                  <div className="dc-admin-map__detail">
                    <div className="dc-admin-map__detail-head">
                      <div>
                        <div className="dc-admin-map__detail-email">{selectedLocation.email}</div>
                        <div className="dc-admin-map__detail-ip">{selectedLocation.ip}</div>
                      </div>
                      <span className={`dc-status-chip dc-status-chip--${selectedLocation.is_active ? "active" : "pending"}`}>
                        {selectedLocation.is_active ? "Active" : "Banned"}
                      </span>
                    </div>

                    <dl className="dc-settings-dl">
                      <div>
                        <dt>Last login</dt>
                        <dd>{formatWhen(selectedLocation.last_login_at)}</dd>
                      </div>
                      <div>
                        <dt>Country</dt>
                        <dd>{selectedLocation.country ?? "Unavailable"}</dd>
                      </div>
                      <div>
                        <dt>Role</dt>
                        <dd>{selectedLocation.role}</dd>
                      </div>
                      <div>
                        <dt>Coordinates</dt>
                        <dd>{formatCoordinates(selectedLocation.latitude, selectedLocation.longitude)}</dd>
                      </div>
                      <div>
                        <dt>Map point</dt>
                        <dd>{selectedLocation.latitude == null || selectedLocation.longitude == null ? "Fallback ocean marker" : "Exact coordinates"}</dd>
                      </div>
                      <div>
                        <dt>User ID</dt>
                        <dd><code className="dc-key-table__mono">{shortId(selectedLocation.user_id)}</code></dd>
                      </div>
                    </dl>
                  </div>
                ) : (
                  <p className="dc-sub" style={{ marginBottom: 0 }}>
                    Select a saved IP to inspect its location details.
                  </p>
                )}

                <div className="dc-admin-map__list" role="list" aria-label="IP locations">
                  {sortedLocations.map((location) => {
                    const selected = location.id === selectedLocationId;
                    return (
                      <button
                        key={location.id}
                        type="button"
                        role="listitem"
                        className={`dc-admin-map__list-item${selected ? " is-selected" : ""}`}
                        onClick={() => setSelectedLocationId(location.id)}
                      >
                        <strong>{location.country ?? "Unknown region"}</strong>
                        <span>{location.email}</span>
                        <span>Last login: {formatWhen(location.last_login_at)}</span>
                        <code>{location.ip}</code>
                      </button>
                    );
                  })}
                </div>
              </div>
            </div>
          </section>

          <section className="dc-settings-section">
            <div className="dc-admin-incidents__head" style={{ marginBottom: "1rem" }}>
              <div>
                <h2 className="dc-settings-h2">User management</h2>
                <p className="dc-sub" style={{ marginBottom: 0 }}>
                  Manage users and their API keys.
                </p>
              </div>
              <div className="dc-admin-incidents__filters" style={{ justifyContent: "flex-end" }}>
                <button
                  type="button"
                  className={`dc-btn ${viewMode === "users" ? "dc-btn-primary" : "dc-btn-ghost"}`}
                  onClick={() => setViewMode("users")}
                >
                  Users
                </button>
                <button
                  type="button"
                  className={`dc-btn ${viewMode === "keys" ? "dc-btn-primary" : "dc-btn-ghost"}`}
                  onClick={() => setViewMode("keys")}
                >
                  API keys
                </button>
              </div>
            </div>

            {viewMode === "users" ? (
              // Существующая таблица пользователей
              <div className="dc-key-table" role="table" aria-label="Users list">
                <div className="dc-key-table__head dc-key-table__head--users" role="row">
                  <div role="columnheader">ID</div>
                  <div role="columnheader">Last login</div>
                  <div role="columnheader">Sessions</div>
                  <div role="columnheader">Status</div>
                  <div role="columnheader" aria-label="Actions" />
                </div>
                {rows.map((user) => (
                  <div className="dc-key-table__row dc-key-table__row--users" role="row" key={user.id}>
                    <div role="cell" title={user.id}>
                      <code className="dc-key-table__mono">{shortId(user.id)}</code>
                    </div>
                    <div role="cell">
                      <span className="dc-admin-last-login">{formatWhen(user.last_login_at)}</span>
                    </div>
                    <div role="cell">
                      <div className="dc-device-status">
                        <span className={`dc-status-chip dc-status-chip--${user.has_active_session ? "active" : "pending"}`}>
                          {user.has_active_session ? "Online" : "Offline"}
                        </span>
                        <span className="dc-device-status__meta">{user.active_sessions_count ?? 0} active</span>
                      </div>
                    </div>
                    <div role="cell">
                      <span className={`dc-status-chip dc-status-chip--${user.is_active ? "active" : "pending"}`}>
                        {user.is_active ? "Active" : "Banned"}
                      </span>
                    </div>
                    <div role="cell" className="dc-key-table__actions">
                      <button
                        type="button"
                        className="dc-btn dc-btn-ghost dc-btn-inline"
                        onClick={() => setSelectedUser(user)}
                      >
                        View
                      </button>
                    </div>
                  </div>
                ))}
                {rows.length === 0 && <p className="dc-sub" style={{ padding: "1rem", textAlign: "center" }}>No users found.</p>}
              </div>
            ) : (
              <div className="dc-key-table" role="table" aria-label="API keys list">
                <div className="dc-key-table__head dc-key-table__head--users" role="row">
                  <div role="columnheader">Name</div>
                  <div role="columnheader">Email</div>          {/* Новая колонка */}
                  <div role="columnheader">Key (masked)</div>
                  <div role="columnheader">Created</div>
                  <div role="columnheader">Last used</div>
                  <div role="columnheader">Status</div>
                  <div role="columnheader" aria-label="Actions" />
                </div>
                {sortedApiKeys.map((key) => (
                  <div className="dc-key-table__row dc-key-table__row--users" role="row" key={key.id}>
                    <div role="cell" title={key.name}>
                      <strong>{key.name}</strong>
                    </div>
                    <div role="cell">                          {/* Новая ячейка */}
                      {key.email}
                    </div>
                    <div role="cell">
                      <code className="dc-key-table__mono">{maskApiKey(key.key)}</code>
                    </div>
                    <div role="cell">
                      {formatWhen(key.created_at)}
                    </div>
                    <div role="cell">
                      {key.last_used_at ? formatWhen(key.last_used_at) : "Never"}
                    </div>
                    <div role="cell">
                      <span className={`dc-status-chip dc-status-chip--${key.is_active ? "active" : "pending"}`}>
                        {key.is_active ? "Active" : "Revoked"}
                      </span>
                    </div>
                    <div role="cell" className="dc-key-table__actions">
                      <button
                        type="button"
                        className="dc-btn dc-btn-ghost dc-btn-inline"
                        disabled={actionBusyKeyId === key.id}
                        onClick={() => handleDeleteApiKey(key.id, key.name)}
                      >
                        {actionBusyKeyId === key.id ? "Deleting..." : "Delete"}
                      </button>
                    </div>
                  </div>
                ))}
                {sortedApiKeys.length === 0 && <p className="dc-sub" style={{ padding: "1rem", textAlign: "center" }}>No API keys found.</p>}
              </div>
            )}
          </section>

          <section className="dc-settings-section">
            <div className="dc-admin-incidents__head">
              <div>
                <h2 className="dc-settings-h2">Incident log</h2>
                <p className="dc-sub" style={{ marginBottom: 0 }}>
                  Recorded security and admin events with severity, user, and structured details.
                </p>
              </div>
              <div className="dc-admin-incidents__filters">
                <label className="dc-field">
                  <span>Type</span>
                  <select className="dc-input" value={incidentTypeFilter} onChange={(e) => setIncidentTypeFilter(e.target.value)}>
                    <option value="">All incidents</option>
                    {uniqueIncidentTypes.map((type) => (
                      <option key={type} value={type}>
                        {prettyIncidentType(type)}
                      </option>
                    ))}
                  </select>
                </label>
                <label className="dc-field">
                  <span>Level</span>
                  <select className="dc-input" value={incidentLevelFilter} onChange={(e) => setIncidentLevelFilter(e.target.value)}>
                    <option value="">All levels</option>
                    <option value="info">info</option>
                    <option value="warning">warning</option>
                    <option value="critical">critical</option>
                    <option value="admin">admin</option>
                  </select>
                </label>
                <label className="dc-field">
                  <span>Limit</span>
                  <select className="dc-input" value={incidentLimit} onChange={(e) => setIncidentLimit(e.target.value)}>
                    <option value="50">50</option>
                    <option value="100">100</option>
                    <option value="250">250</option>
                    <option value="500">500</option>
                  </select>
                </label>
              </div>
            </div>

            {incidents.length === 0 ? (
              <p className="dc-sub" style={{ marginTop: "0.75rem", marginBottom: 0 }}>
                No incidents match the current filters.
              </p>
            ) : (
              <div className="dc-admin-incidents__list">
                {incidents.map((incident) => (
                  <button
                    key={incident.id}
                    type="button"
                    className="dc-admin-incidents__item"
                    onClick={() => setSelectedIncident(incident)}
                  >
                    <div className="dc-admin-incidents__item-top">
                      <strong>{prettyIncidentType(incident.incident_type)}</strong>
                      <span className={`dc-status-chip dc-status-chip--${incident.notification_type === "warning" || incident.notification_type === "critical" ? "pending" : "active"}`}>
                        {incident.notification_type}
                      </span>
                    </div>
                    <div className="dc-admin-incidents__item-meta">
                      <span>{incident.email}</span>
                      <span>{formatWhen(incident.timestamp)}</span>
                      <span>Weight: {incident.weight}</span>
                    </div>
                    <p className="dc-admin-incidents__item-message">{incident.message}</p>
                  </button>
                ))}
              </div>
            )}
          </section>
        </>
      )}

      {/* Модалка пользователя - без изменений */}
      {selectedUser ? (
        <div
          className="dc-modal"
          role="dialog"
          aria-modal="true"
          aria-label={`User ${selectedUser.email}`}
          onClick={(e) => {
            if (e.target === e.currentTarget) setSelectedUser(null);
          }}
        >
          <div className="dc-modal__panel">
            <div className="dc-modal__head">
              <div className="dc-modal__title">User details</div>
              <button type="button" className="dc-btn dc-btn-ghost dc-btn-inline" onClick={() => setSelectedUser(null)}>
                Close
              </button>
            </div>

            <dl className="dc-settings-dl">
              <div>
                <dt>ID</dt>
                <dd><code className="dc-key-table__mono">{selectedUser.id}</code></dd>
              </div>
              <div>
                <dt>Email</dt>
                <dd>{selectedUser.email}</dd>
              </div>
              <div>
                <dt>Hash</dt>
                <dd><code className="dc-key-table__mono">{maskHash(selectedUser.password_hash)}</code></dd>
              </div>
              <div>
                <dt>Status</dt>
                <dd>{selectedUser.is_active ? "Active" : "Banned"}</dd>
              </div>
              <div>
                <dt>Sessions</dt>
                <dd>
                  <span className={`dc-status-chip dc-status-chip--${selectedUser.has_active_session ? "active" : "pending"}`}>
                    {selectedUser.has_active_session ? "Online" : "Offline"}
                  </span>
                  {" "}
                  ({selectedUser.active_sessions_count ?? 0} active)
                </dd>
              </div>
              <div>
                <dt>Last login</dt>
                <dd>{formatWhen(selectedUser.last_login_at)}</dd>
              </div>
            </dl>

            {selectedUser.is_active ? (
              <div style={{ marginTop: "1rem" }}>
                <div className="dc-field">
                  <label htmlFor="ban-reason">Ban reason</label>
                  <input
                    id="ban-reason"
                    className="dc-input"
                    value={banReason}
                    onChange={(e) => setBanReason(e.target.value)}
                    disabled={selectedActionBusy}
                    placeholder="Abuse, spam, policy violation..."
                  />
                </div>
                <div className="dc-field" style={{ marginBottom: 0 }}>
                  <label htmlFor="ban-duration">Ban time (minutes)</label>
                  <input
                    id="ban-duration"
                    className="dc-input"
                    type="number"
                    min="1"
                    step="1"
                    value={banDuration}
                    onChange={(e) => setBanDuration(e.target.value)}
                    disabled={selectedActionBusy}
                  />
                </div>
              </div>
            ) : null}

            <div className="dc-modal__actions">
              <button
                type="button"
                className="dc-btn dc-btn-ghost dc-btn-inline"
                disabled={selectedActionBusy}
                onClick={async () => {
                  if (!token) return;
                  if (!window.confirm(`Revoke all active sessions for ${selectedUser.email}?`)) return;
                  setErr(null);
                  setOkMsg(null);
                  setActionBusyId(selectedUser.id);
                  try {
                    const res = await revokeAdminUserSessions(token, selectedUser.id);
                    setOkMsg(
                      res.revoked_sessions_count > 0
                        ? `Revoked ${res.revoked_sessions_count} active session(s) for ${selectedUser.email}.`
                        : `No active sessions to revoke for ${selectedUser.email}.`,
                    );
                    await refresh();
                  } catch (e) {
                    setErr(e);
                  } finally {
                    setActionBusyId(null);
                  }
                }}
              >
                {selectedActionBusy ? "Working..." : "Revoke sessions"}
              </button>
              <button
                type="button"
                className="dc-btn dc-btn-ghost dc-btn-inline"
                disabled={selectedActionBusy}
                onClick={async () => {
                  if (!token) return;
                  const nextAction = selectedUser.is_active ? "ban" : "unban";
                  if (!window.confirm(`${nextAction === "ban" ? "Ban" : "Unban"} user ${selectedUser.email}?`)) return;
                  const parsedBanDuration = Number.parseInt(banDuration, 10);
                  if (selectedUser.is_active && (!banReason.trim() || Number.isNaN(parsedBanDuration) || parsedBanDuration <= 0)) {
                    setErr(new Error("Ban reason and positive ban time are required."));
                    return;
                  }
                  setErr(null);
                  setOkMsg(null);
                  setActionBusyId(selectedUser.id);
                  try {
                    if (selectedUser.is_active) {
                      await banAdminUser(token, selectedUser.id, {
                        ban_reason: banReason.trim(),
                        message: "User was banned by an administrator.",
                        time_ban: parsedBanDuration,
                      });
                      setOkMsg(`User ${selectedUser.email} banned.`);
                    } else {
                      await unbanAdminUser(token, selectedUser.id, {
                        ban_reason: "",
                        message: "User was unbanned by an administrator.",
                        time_ban: 0,
                      });
                      setOkMsg(`User ${selectedUser.email} unbanned.`);
                    }
                    setSelectedUser(null);
                    await refresh();
                  } catch (e) {
                    setErr(e);
                  } finally {
                    setActionBusyId(null);
                  }
                }}
              >
                {selectedActionBusy ? (selectedUser.is_active ? "Banning..." : "Unbanning...") : (selectedUser.is_active ? "Ban" : "Unban")}
              </button>
              <button
                type="button"
                className="dc-btn dc-btn-ghost dc-btn-inline"
                disabled={selectedActionBusy}
                onClick={async () => {
                  if (!token) return;
                  const nextRole = selectedIsAdmin ? "user" : "admin";
                  if (!window.confirm(`Set role ${nextRole} for ${selectedUser.email}?`)) return;
                  setErr(null);
                  setOkMsg(null);
                  setActionBusyId(selectedUser.id);
                  try {
                    await changeAdminUserRole(token, selectedUser.id, {
                      ban_reason: "Admin panel action",
                      message: `User role changed to ${selectedIsAdmin ? "user" : "admin"}.`,
                      time_ban: 0,
                    });
                    setOkMsg(`User ${selectedUser.email} changed to ${selectedIsAdmin ? "user" : "admin"}.`);
                    setSelectedUser(null);
                    await refresh();
                  } catch (e) {
                    setErr(e);
                  } finally {
                    setActionBusyId(null);
                  }
                }}
              >
                {selectedActionBusy ? "Saving..." : (selectedIsAdmin ? "User" : "Admin")}
              </button>
              <button
                type="button"
                className="dc-btn dc-btn-ghost dc-btn-inline"
                disabled={selectedActionBusy}
                onClick={async () => {
                  if (!token) return;
                  if (!window.confirm(`Delete user ${selectedUser.email}? This action cannot be undone.`)) return;
                  setErr(null);
                  setOkMsg(null);
                  setActionBusyId(selectedUser.id);
                  try {
                    await deleteAdminUser(token, selectedUser.id);
                    setOkMsg(`User ${selectedUser.email} deleted.`);
                    setSelectedUser(null);
                    await refresh();
                  } catch (e) {
                    setErr(e);
                  } finally {
                    setActionBusyId(null);
                  }
                }}
              >
                {selectedActionBusy ? "Deleting..." : "Delete user"}
              </button>
            </div>
          </div>
        </div>
      ) : null}

      {selectedIncident ? (
        <div
          className="dc-modal"
          role="dialog"
          aria-modal="true"
          aria-label={`Incident ${selectedIncident.id}`}
          onClick={(e) => {
            if (e.target === e.currentTarget) setSelectedIncident(null);
          }}
        >
          <div className="dc-modal__panel">
            <div className="dc-modal__head">
              <div className="dc-modal__title">Incident details</div>
              <button type="button" className="dc-btn dc-btn-ghost dc-btn-inline" onClick={() => setSelectedIncident(null)}>
                Close
              </button>
            </div>

            <dl className="dc-settings-dl">
              <div>
                <dt>Type</dt>
                <dd>{prettyIncidentType(selectedIncident.incident_type)}</dd>
              </div>
              <div>
                <dt>User</dt>
                <dd>{selectedIncident.email}</dd>
              </div>
              <div>
                <dt>When</dt>
                <dd>{formatWhen(selectedIncident.timestamp)}</dd>
              </div>
              <div>
                <dt>Level</dt>
                <dd>{selectedIncident.notification_type}</dd>
              </div>
              <div>
                <dt>Weight</dt>
                <dd>{selectedIncident.weight}</dd>
              </div>
              <div>
                <dt>Incident ID</dt>
                <dd><code className="dc-key-table__mono">{selectedIncident.id}</code></dd>
              </div>
            </dl>

            <div className="dc-settings-section">
              <h3 className="dc-settings-h2">Message</h3>
              <p className="dc-sub" style={{ marginBottom: "0.75rem" }}>{selectedIncident.message}</p>
              <pre className="dc-modal__code">{serializeDetails(selectedIncident.details)}</pre>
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