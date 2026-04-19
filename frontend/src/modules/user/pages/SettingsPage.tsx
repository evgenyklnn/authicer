import {
  useCallback,
  useEffect,
  useId,
  useRef,
  useState,
  type ChangeEvent,
  type FormEvent,
} from "react";
import { Link } from "react-router-dom";
import { ApiErrorDisplay } from "@/shared/components/ApiErrorDisplay";
import {
  changePassword,
  deleteAvatar,
  fetchAvatarBlobUrl,
  getMe,
  uploadAvatar,
} from "@/shared/api/me";
import { getAccessToken } from "@/shared/session";
import type { MeResponse } from "@/shared/api/types";

export function SettingsPage() {
  const token = getAccessToken()!;
  const fileInputId = useId();

  const [me, setMe] = useState<MeResponse | null>(null);
  const [loadErr, setLoadErr] = useState<unknown>(null);
  const [avatarPreview, setAvatarPreview] = useState<string | null>(null);

  const [currentPass, setCurrentPass] = useState("");
  const [newPass, setNewPass] = useState("");
  const [confirmPass, setConfirmPass] = useState("");
  const [passBusy, setPassBusy] = useState(false);
  const [passErr, setPassErr] = useState<unknown>(null);
  const [passOk, setPassOk] = useState(false);

  const [avatarBusy, setAvatarBusy] = useState(false);
  const [avatarErr, setAvatarErr] = useState<unknown>(null);

  const avatarObjectUrlRef = useRef<string | null>(null);
  /** After upload we already show a local blob URL; skip redundant GET /me/avatar. */
  const skipNextAvatarBlobFetch = useRef(false);

  const refreshMe = useCallback(async () => {
    setLoadErr(null);
    const data = await getMe(token);
    setMe(data);
  }, [token]);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const data = await getMe(token);
        if (!cancelled) setMe(data);
      } catch (e) {
        if (!cancelled) setLoadErr(e);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [token]);

  useEffect(() => {
    return () => {
      if (avatarObjectUrlRef.current) {
        URL.revokeObjectURL(avatarObjectUrlRef.current);
        avatarObjectUrlRef.current = null;
      }
    };
  }, []);

  useEffect(() => {
    if (!me) return;
    let cancelled = false;

    if (!me.avatar_url) {
      if (avatarObjectUrlRef.current) {
        URL.revokeObjectURL(avatarObjectUrlRef.current);
        avatarObjectUrlRef.current = null;
      }
      setAvatarPreview(null);
      skipNextAvatarBlobFetch.current = false;
      return () => {
        cancelled = true;
      };
    }

    if (skipNextAvatarBlobFetch.current) {
      skipNextAvatarBlobFetch.current = false;
      return () => {
        cancelled = true;
      };
    }

    (async () => {
      if (avatarObjectUrlRef.current) {
        URL.revokeObjectURL(avatarObjectUrlRef.current);
        avatarObjectUrlRef.current = null;
      }
      setAvatarPreview(null);
      try {
        const url = await fetchAvatarBlobUrl(token);
        if (cancelled || !url) return;
        avatarObjectUrlRef.current = url;
        setAvatarPreview(url);
      } catch {
        if (!cancelled) setAvatarPreview(null);
      }
    })();

    return () => {
      cancelled = true;
    };
  }, [me?.id, me?.avatar_url, token]);

  async function onPasswordSubmit(e: FormEvent) {
    e.preventDefault();
    setPassErr(null);
    setPassOk(false);
    if (newPass !== confirmPass) {
      setPassErr(new Error("New password and confirmation do not match."));
      return;
    }
    setPassBusy(true);
    try {
      await changePassword(token, currentPass, newPass);
      setCurrentPass("");
      setNewPass("");
      setConfirmPass("");
      setPassOk(true);
      await refreshMe();
    } catch (err) {
      setPassErr(err);
    } finally {
      setPassBusy(false);
    }
  }

  async function onPickAvatar(e: ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    setAvatarErr(null);

    skipNextAvatarBlobFetch.current = true;
    if (avatarObjectUrlRef.current) {
      URL.revokeObjectURL(avatarObjectUrlRef.current);
      avatarObjectUrlRef.current = null;
    }
    const localUrl = URL.createObjectURL(file);
    avatarObjectUrlRef.current = localUrl;
    setAvatarPreview(localUrl);

    setAvatarBusy(true);
    try {
      await uploadAvatar(token, file);
      await refreshMe();
    } catch (err) {
      skipNextAvatarBlobFetch.current = false;
      if (avatarObjectUrlRef.current) {
        URL.revokeObjectURL(avatarObjectUrlRef.current);
        avatarObjectUrlRef.current = null;
      }
      setAvatarPreview(null);
      setAvatarErr(err);
      try {
        await refreshMe();
      } catch {
        /* ignore */
      }
    } finally {
      setAvatarBusy(false);
    }
  }

  async function onRemoveAvatar() {
    setAvatarErr(null);
    skipNextAvatarBlobFetch.current = false;
    setAvatarBusy(true);
    try {
      await deleteAvatar(token);
      await refreshMe();
    } catch (err) {
      setAvatarErr(err);
    } finally {
      setAvatarBusy(false);
    }
  }

  if (loadErr) {
    return (
      <div className="dc-card">
        <h1>Settings</h1>
        <ApiErrorDisplay error={loadErr} />
        <p className="dc-sub" style={{ marginBottom: 0 }}>
          <Link to="/login">Log in</Link> again if your session expired.
        </p>
      </div>
    );
  }

  if (!me) {
    return (
      <div className="dc-card">
        <h1>Settings</h1>
        <p className="dc-sub">Loading…</p>
      </div>
    );
  }

  return (
    <div className="dc-card dc-settings">
      <h1>Settings</h1>
      <section className="dc-settings-section" aria-labelledby="settings-profile-heading">
        <h2 id="settings-profile-heading" className="dc-settings-h2">
          Profile
        </h2>
        <dl className="dc-settings-dl">
          <div>
            <dt>Email</dt>
            <dd>{me.email}</dd>
          </div>
          <div>
            <dt>Role</dt>
            <dd>{me.role}</dd>
          </div>
          <div>
            <dt>2FA</dt>
            <dd>{me.two_factor_enabled ? "On" : "Off"}</dd>
          </div>
        </dl>
      </section>

      <section className="dc-settings-section" aria-labelledby="settings-avatar-heading">
        <h2 id="settings-avatar-heading" className="dc-settings-h2">
          Avatar
        </h2>
        {avatarErr ? <ApiErrorDisplay error={avatarErr} /> : null}
        <div className="dc-avatar-row">
          <div className="dc-avatar-preview" aria-hidden={!avatarPreview}>
            {avatarPreview ? (
              <img src={avatarPreview} alt="" width={96} height={96} />
            ) : (
              <span className="dc-avatar-placeholder" aria-hidden>
                {me.email.slice(0, 1).toUpperCase()}
              </span>
            )}
          </div>
          <div className="dc-avatar-actions">
            <input
              id={fileInputId}
              type="file"
              accept="image/jpeg,image/png,image/webp"
              className="sr-only"
              onChange={onPickAvatar}
              disabled={avatarBusy}
            />
            <label htmlFor={fileInputId} className="dc-btn dc-btn-primary dc-btn-inline">
              {avatarBusy ? "Uploading…" : "Upload image"}
            </label>
            {me.avatar_url ? (
              <button
                type="button"
                className="dc-btn dc-btn-ghost dc-btn-inline"
                onClick={() => void onRemoveAvatar()}
                disabled={avatarBusy}
              >
                Remove avatar
              </button>
            ) : null}
          </div>
        </div>
      </section>

      <section className="dc-settings-section" aria-labelledby="settings-password-heading">
        <h2 id="settings-password-heading" className="dc-settings-h2">
          Password
        </h2>
        {passErr ? <ApiErrorDisplay error={passErr} /> : null}
        {passOk ? (
          <p className="dc-alert" role="status" style={{ borderColor: "rgba(5, 120, 80, 0.35)", background: "rgba(5, 120, 80, 0.08)", color: "#0d4a3a" }}>
            Password updated.
          </p>
        ) : null}
        <form onSubmit={(e) => void onPasswordSubmit(e)}>
          <div className="dc-field">
            <label htmlFor="settings-current-pass">Current password</label>
            <input
              id="settings-current-pass"
              className="dc-input"
              type="password"
              autoComplete="current-password"
              value={currentPass}
              onChange={(e) => setCurrentPass(e.target.value)}
              required
            />
          </div>
          <div className="dc-field">
            <label htmlFor="settings-new-pass">New password</label>
            <input
              id="settings-new-pass"
              className="dc-input"
              type="password"
              autoComplete="new-password"
              value={newPass}
              onChange={(e) => setNewPass(e.target.value)}
              required
              minLength={8}
            />
          </div>
          <div className="dc-field">
            <label htmlFor="settings-confirm-pass">Confirm new password</label>
            <input
              id="settings-confirm-pass"
              className="dc-input"
              type="password"
              autoComplete="new-password"
              value={confirmPass}
              onChange={(e) => setConfirmPass(e.target.value)}
              required
              minLength={8}
            />
          </div>
          <button type="submit" className="dc-btn dc-btn-primary" disabled={passBusy}>
            {passBusy ? <span className="dc-spinner" aria-hidden /> : null}
            {passBusy ? "Updating…" : "Update password"}
          </button>
        </form>
      </section>

      <p className="dc-sub" style={{ marginBottom: 0, marginTop: "1.25rem" }}>
        <Link to="/">Home</Link>
        {" · "}
        <Link to="/totp-setup">Security (2FA)</Link>
      </p>
    </div>
  );
}
