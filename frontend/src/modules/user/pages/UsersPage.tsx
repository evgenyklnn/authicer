import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { banAdminUser, changeAdminUserRole, getAdminIpLocations, getAdminUsers, unbanAdminUser } from "@/shared/api/admin";
import { ApiErrorDisplay } from "@/shared/components/ApiErrorDisplay";
import { getAccessToken } from "@/shared/session";
import type { AdminIpLocationOut, AdminUserOut } from "@/shared/api/types";

function maskHash(value?: string | null) {
  if (!value) return "Unavailable";
  const visible = Math.max(1, Math.floor(value.length / 2));
  return `${value.slice(0, visible)}${"*".repeat(value.length - visible)}`;
}

function shortId(value: string) {
  if (value.length <= 18) return value;
  return `${value.slice(0, 8)}...${value.slice(-6)}`;
}

const FALLBACK_LATITUDE = -8;
const FALLBACK_LONGITUDE = -140;

function formatCoordinates(latitude: number | null, longitude: number | null) {
  if (latitude == null || longitude == null) return "Coordinates unavailable";
  const ns = latitude >= 0 ? "N" : "S";
  const ew = longitude >= 0 ? "E" : "W";
  return `${Math.abs(latitude).toFixed(2)}° ${ns}, ${Math.abs(longitude).toFixed(2)}° ${ew}`;
}

function isLocationRenderable(location: AdminIpLocationOut) {
  return location.latitude != null && location.longitude != null;
}

export function UsersPage() {
  const token = getAccessToken();
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState<unknown>(null);
  const [okMsg, setOkMsg] = useState<string | null>(null);
  const [users, setUsers] = useState<AdminUserOut[]>([]);
  const [locations, setLocations] = useState<AdminIpLocationOut[]>([]);
  const [selectedLocationId, setSelectedLocationId] = useState<string | null>(null);
  const [actionBusyId, setActionBusyId] = useState<string | null>(null);
  const [selectedUser, setSelectedUser] = useState<AdminUserOut | null>(null);
  const [banReason, setBanReason] = useState("");
  const [banDuration, setBanDuration] = useState("60");

  async function refresh() {
    if (!token) {
      setLoading(false);
      return;
    }
    setErr(null);
    setLoading(true);
    try {
      const [usersRes, locationsRes] = await Promise.all([
        getAdminUsers(token),
        getAdminIpLocations(token),
      ]);
      setUsers(usersRes.users ?? []);
      setLocations(locationsRes.locations ?? []);
    } catch (e) {
      setErr(e);
      setUsers([]);
      setLocations([]);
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
    return [...users].sort((a, b) => a.email.localeCompare(b.email));
  }, [users]);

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

  return (
    <div className="dc-card">
      <h1>IP map</h1>
      <p className="dc-sub">Admin-only view of stored login IPs, plotted on a world map with a quick selector.</p>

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
      ) : !token ? null : err ? null : rows.length === 0 ? (
        <p className="dc-sub">No users found.</p>
      ) : (
        <>
          <section className="dc-admin-map">
            <div className="dc-admin-map__hero">
              <div>
                <span className="dc-hero-eyebrow">Admin geoview</span>
                <h2 className="dc-settings-h2 dc-admin-map__title">Live footprint of known IP addresses</h2>
                <p className="dc-sub dc-admin-map__sub">
                  Every marker represents the latest saved IP for a user account. Select one from the list or click a marker to inspect it.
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
                        <code>{location.ip}</code>
                      </button>
                    );
                  })}
                </div>
              </div>
            </div>
          </section>

          <section className="dc-settings-section">
            <h2 className="dc-settings-h2">User controls</h2>
            <div className="dc-key-table" role="table" aria-label="Users list">
              <div className="dc-key-table__head dc-key-table__head--users" role="row">
                <div role="columnheader">ID</div>
                <div role="columnheader">Status</div>
                <div role="columnheader" aria-label="Actions" />
              </div>
              {rows.map((user) => (
                <div className="dc-key-table__row dc-key-table__row--users" role="row" key={user.id}>
                  <div role="cell" title={user.id}>
                    <code className="dc-key-table__mono">{shortId(user.id)}</code>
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
            </div>
          </section>
        </>
      )}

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
