import { useEffect } from "react";
import { Link, Outlet, useLocation } from "react-router-dom";
import { SiteBackdropVideo } from "@/layouts/SiteBackdropVideo";
import { getAccessToken } from "@/shared/session";
import { readJwtEmail } from "@/shared/jwt";

export function AppLayout() {
  const { pathname } = useLocation();
  const token = getAccessToken();

  useEffect(() => {
    document.documentElement.classList.toggle("dc-root--app", Boolean(token));
    return () => document.documentElement.classList.remove("dc-root--app");
  }, [token]);
  const email = token ? readJwtEmail(token) : null;
  const isHome = pathname === "/";
  const isAppWide = pathname.startsWith("/app");

  return (
    <div className={`dc-shell${token ? " dc-shell--app" : ""}`}>
      {token ? null : <SiteBackdropVideo />}
      <div className="dc-shell__foreground">
        <header className="dc-topbar">
          <Link to="/" className="dc-brand">
            <span className="dc-brand-mark">A</span>
            <span className="dc-brand-text">Authicer</span>
          </Link>
          <nav className="dc-topnav" aria-label="Main">
            {token ? (
              <>
                <span className="dc-topnav-user">{email ?? "Signed in"}</span>
                <Link to="/app/settings">Settings</Link>
                <Link to="/totp-setup">Security</Link>
                <Link to="/logout">Log out</Link>
              </>
            ) : (
              <>
                <Link to="/login">Log in</Link>
                <Link to="/register">Register</Link>
                <Link to="/oauth" className="dc-topnav-accent">
                  OAuth
                </Link>
              </>
            )}
          </nav>
        </header>
        <main className={`dc-main${isHome ? " dc-main--home" : ""}${isAppWide ? " dc-main--app" : ""}`}>
          <Outlet />
        </main>
      </div>
    </div>
  );
}
