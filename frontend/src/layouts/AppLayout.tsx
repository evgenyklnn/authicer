import { Link, Outlet, useLocation } from "react-router-dom";
import { SiteBackdropVideo } from "@/layouts/SiteBackdropVideo";
import { getAccessToken } from "@/shared/session";
import { readJwtEmail } from "@/shared/jwt";

export function AppLayout() {
  const { pathname } = useLocation();
  const token = getAccessToken();
  const email = token ? readJwtEmail(token) : null;
  const isHome = pathname === "/";

  return (
    <div className="dc-shell">
      <SiteBackdropVideo />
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
        <main className={`dc-main${isHome ? " dc-main--home" : ""}`}>
          <Outlet />
        </main>
      </div>
    </div>
  );
}
