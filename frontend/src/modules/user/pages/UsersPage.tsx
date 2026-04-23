import { useEffect, useMemo, useState } from "react";
import { Link, Navigate } from "react-router-dom";
import { banAdminUser, changeAdminUserRole, getAdminUsers, unbanAdminUser } from "@/shared/api/admin";
import { getMe } from "@/shared/api/me";
import { ApiErrorDisplay } from "@/shared/components/ApiErrorDisplay";
import { getAccessToken } from "@/shared/session";
import type { AdminUserOut } from "@/shared/api/types";

function maskHash(value?: string | null) {
  if (!value) return "Unavailable";
  const visible = Math.max(1, Math.floor(value.length / 2));
  return `${value.slice(0, visible)}${"*".repeat(value.length - visible)}`;
}

function shortId(value: string) {
  if (value.length <= 18) return value;
  return `${value.slice(0, 8)}...${value.slice(-6)}`;
}

export function UsersPage() {
  const token = getAccessToken();
  const [loading, setLoading] = useState(true);
  const [authorized, setAuthorized] = useState<boolean | null>(null);
  const [err, setErr] = useState<unknown>(null);
  const [okMsg, setOkMsg] = useState<string | null>(null);
  const [users, setUsers] = useState<AdminUserOut[]>([]);
  const [actionBusyId, setActionBusyId] = useState<string | null>(null);
  const [selectedUser, setSelectedUser] = useState<AdminUserOut | null>(null);
  const [banReason, setBanReason] = useState("");
  const [banDuration, setBanDuration] = useState("60");

  async function refresh() {
    if (!token) return;
    setErr(null);
    setLoading(true);
    try {
      const me = await getMe(token);
      const admin = me.role === "admin";
      setAuthorized(admin);
      if (!admin) {
        setUsers([]);
        return;
      }

      const res = await getAdminUsers(token);
      setUsers(res.users ?? []);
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
    return [...users].sort((a, b) => a.email.localeCompare(b.email));
  }, [users]);

  const selectedIsAdmin = selectedUser?.role === "admin";
  const selectedActionBusy = actionBusyId === selectedUser?.id;

  useEffect(() => {
    if (!selectedUser) return;
    setBanReason("");
    setBanDuration("60");
  }, [selectedUser]);

  if (!token) return null;
  if (authorized === false) return <Navigate to="/app/settings" replace />;

  return (
    <div className="dc-card">
      <h1>Users</h1>
      <p className="dc-sub">Admin-only view of registered users.</p>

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
      ) : rows.length === 0 ? (
        <p className="dc-sub">No users found.</p>
      ) : (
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
