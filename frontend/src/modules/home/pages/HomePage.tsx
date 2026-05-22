import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { getAccessToken } from "@/shared/session";
import { readJwtEmail, readJwtRole } from "@/shared/jwt";

// Функция получения публичного IP
async function getClientIp(): Promise<string> {
  try {
    const response = await fetch("https://api.ipify.org?format=json");
    const data = await response.json();
    return data.ip;
  } catch {
    return "";
  }
}

export function HomePage() {
  const token = getAccessToken();
  const email = token ? readJwtEmail(token) : null;
  const isAdmin = token ? readJwtRole(token) === "admin" : false;
  const [coords, setCoords] = useState<{ lat: number; lon: number } | null>(null);
  const [geoErr, setGeoErr] = useState<string | null>(null);
  const [geoLoading, setGeoLoading] = useState(false);
  const [ip, setIp] = useState<string | null>(null);
  const [ipLoading, setIpLoading] = useState(true);
  const [ipErr, setIpErr] = useState<string | null>(null);

  // Получение IP
  useEffect(() => {
    if (!token) {
      setIpLoading(false);
      return;
    }
    let cancelled = false;
    setIpLoading(true);
    getClientIp()
      .then((ipAddress) => {
        if (cancelled) return;
        if (ipAddress) {
          setIp(ipAddress);
          setIpErr(null);
        } else {
          setIpErr("Unable to detect IP address.");
        }
      })
      .catch(() => {
        if (cancelled) return;
        setIpErr("Failed to retrieve IP.");
      })
      .finally(() => {
        if (!cancelled) setIpLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [token]);

  // Получение геолокации (как было)
  useEffect(() => {
    if (!token) return;
    if (!("geolocation" in navigator)) {
      setGeoErr("Geolocation is not supported in this browser.");
      return;
    }
    let cancelled = false;
    setGeoLoading(true);
    navigator.geolocation.getCurrentPosition(
      (position) => {
        if (cancelled) return;
        setCoords({
          lat: position.coords.latitude,
          lon: position.coords.longitude,
        });
        setGeoErr(null);
        setGeoLoading(false);
      },
      (err) => {
        if (cancelled) return;
        if (err.code === err.PERMISSION_DENIED) {
          setGeoErr("Location access denied. Allow location in browser settings.");
        } else {
          setGeoErr("Unable to resolve current location.");
        }
        setGeoLoading(false);
      },
      {
        enableHighAccuracy: true,
        timeout: 10000,
        maximumAge: 60000,
      },
    );
    return () => {
      cancelled = true;
    };
  }, [token]);

  const mapSrc = useMemo(() => {
    if (!coords) return null;
    const delta = 0.02;
    const left = coords.lon - delta;
    const right = coords.lon + delta;
    const top = coords.lat + delta;
    const bottom = coords.lat - delta;
    const marker = `${coords.lat},${coords.lon}`;
    return `https://www.openstreetmap.org/export/embed.html?bbox=${left}%2C${bottom}%2C${right}%2C${top}&layer=mapnik&marker=${marker}`;
  }, [coords]);

  if (!token) {
    return (
      <div className="dc-card dc-hero">
        <span className="dc-hero-eyebrow">Identity &amp; access</span>
        <h1>Welcome to Authicer</h1>
        <p className="dc-sub">Secure sign-in, OAuth, and optional authenticator 2FA — all in one flow.</p>
        <div className="dc-hero-actions">
          <Link to="/login" className="dc-btn dc-btn-primary" style={{ textAlign: "center" }}>
            Log in
          </Link>
          <Link to="/register" className="dc-btn dc-btn-ghost" style={{ textAlign: "center" }}>
            Create an account
          </Link>
        </div>
        <p className="dc-hero-links">
          <Link to="/oauth">Continue with OAuth</Link>
        </p>
      </div>
    );
  }

  return (
    <div className="dc-card dc-hero dc-location">
      <span className="dc-hero-eyebrow">Location</span>
      <h1>Map and geolocation</h1>
      <p className="dc-sub" style={{ marginBottom: "1rem" }}>
        {email ? (
          <>
            Logged in as <strong>{email}</strong>. Current coordinates are shown below.
          </>
        ) : (
          "Current coordinates are shown below."
        )}
      </p>

      {isAdmin ? (
        <div className="dc-hero-actions" style={{ marginBottom: "1rem" }}>
          <Link to="/flvby" className="dc-btn dc-btn-primary" style={{ textAlign: "center" }}>
            Open admin IP map
          </Link>
        </div>
      ) : null}

      <div className="dc-location-map-wrap" aria-live="polite">
        {geoLoading ? <p className="dc-sub">Detecting your location...</p> : null}
        {!geoLoading && geoErr ? <p className="dc-alert">{geoErr}</p> : null}
        {!geoLoading && !geoErr && mapSrc ? (
          <iframe
            title="Current geolocation map"
            src={mapSrc}
            className="dc-location-map"
            loading="lazy"
            referrerPolicy="no-referrer-when-downgrade"
          />
        ) : null}
      </div>

      {coords ? (
        <div className="dc-muted-box" style={{ marginTop: "1rem", textAlign: "left" }}>
          <p style={{ margin: "0 0 0.5rem 0" }}>
            <strong>Coordinates:</strong><br />
            Latitude: <code>{coords.lat.toFixed(6)}</code><br />
            Longitude: <code>{coords.lon.toFixed(6)}</code>
          </p>
          <p style={{ margin: 0 }}>
            <strong>IP address:</strong><br />
            {ipLoading ? "Detecting IP..." : ipErr ? <span className="dc-alert" style={{ display: "inline-block", margin: 0 }}>{ipErr}</span> : <code>{ip}</code>}
          </p>
        </div>
      ) : null}

      <p className="dc-hero-links">
        <Link to="/app/settings">Settings</Link>
        {" · "}
        <Link to="/app/oauth-apps">OAuth applications</Link>
        {" · "}
        <Link to="/app/settings/profile">Profile</Link>
        {" · "}
        <Link to="/app/api-keys">API keys</Link>
        {" · "}
        <Link to="/app/api-docs">API docs</Link>
        {" · "}
        <Link to="/totp-setup">2FA</Link>
      </p>
    </div>
  );
}