import { Link } from "react-router-dom";

export function BannedPage() {
  return (
    <>
      <div className="dc-backdrop" aria-hidden="true">
        <div className="dc-backdrop__media">
          <img className="dc-backdrop__image" src="/media/ban.gif" alt="" />
        </div>
        <div className="dc-backdrop__scrim" />
        <div className="dc-backdrop__vignette" />
      </div>

      <div className="dc-card">
        <h1>Account blocked</h1>
        <p className="dc-sub">Your account is temporarily banned. Access to protected pages is disabled until the ban expires or an administrator removes it.</p>
        <p className="dc-sub" style={{ marginBottom: "0.75rem" }}>
          If you think this is a mistake, contact an administrator and try again later.
        </p>
        <p className="dc-sub" style={{ marginBottom: 0 }}>
          <Link to="/login">Back to login</Link>
        </p>
      </div>
    </>
  );
}
