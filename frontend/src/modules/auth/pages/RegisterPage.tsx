import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { register } from "@/shared/api/auth";
import { ApiErrorDisplay } from "@/shared/components/ApiErrorDisplay";

async function getClientIp(): Promise<string> {
  try {
    const response = await fetch("https://api.ipify.org?format=json");
    const data = await response.json();
    return data.ip;
  } catch {
    return ""; // fallback – пустая строка, если не удалось получить IP
  }
}

export function RegisterPage() {
  const nav = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState<unknown>(null);
  const [done, setDone] = useState<string | null>(null);

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    setErr(null);
    setLoading(true);
    try {
      const ip = await getClientIp();
      const res = await register(email, password, ip);
      setDone(res.email);
    } catch (e) {
      setErr(e);
    } finally {
      setLoading(false);
    }
  }

  if (done) {
    return (
      <div className="dc-card">
        <h1>Account created</h1>
        <p className="dc-sub">
          You can sign in as <strong>{done}</strong>.
        </p>
        <button type="button" className="dc-btn dc-btn-primary" onClick={() => nav("/login")}>
          Continue to log in
        </button>
      </div>
    );
  }

  return (
    <div className="dc-card">
      <h1>Create account</h1>
      <p className="dc-sub">Password: 8+ chars, at least one letter and one digit.</p>
      {err ? <ApiErrorDisplay error={err} /> : null}
      <form onSubmit={onSubmit}>
        <div className="dc-field">
          <label htmlFor="reg-email">Email</label>
          <input
            id="reg-email"
            className="dc-input"
            type="email"
            autoComplete="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            required
          />
        </div>
        <div className="dc-field">
          <label htmlFor="reg-pass">Password</label>
          <input
            id="reg-pass"
            className="dc-input"
            type="password"
            autoComplete="new-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
            minLength={8}
          />
        </div>
        <button type="submit" className="dc-btn dc-btn-primary" disabled={loading}>
          {loading ? <span className="dc-spinner" aria-hidden /> : null}
          {loading ? "Creating…" : "Register"}
        </button>
      </form>
      <p className="dc-sub" style={{ marginBottom: 0, marginTop: "1.25rem" }}>
        Already have an account? <Link to="/login">Log in</Link>
      </p>
    </div>
  );
}
