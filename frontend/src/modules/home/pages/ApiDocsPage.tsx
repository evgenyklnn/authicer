import { Link } from "react-router-dom";

const SAMPLE_BODY_CHALLENGE = `{
  "app_id": "demo",
  "email": "buyer@example.com",
  "fingerprint": "fp-demo-1"
}`;

const SAMPLE_BODY_REGISTER = `{
  "user_id": "<USER_ID>",
  "app_id": "demo",
  "fingerprint": "fp-demo-1"
}`;

const SAMPLE_BODY_VERIFY = `{
  "device_id": "<DEVICE_ID>",
  "signature": "<SIGNATURE_B64URL>"
}`;

export function ApiDocsPage() {
  return (
    <div className="dc-card">
      <h1>External REST API docs</h1>
      <p className="dc-sub">
        Endpoints for external client integration via API key header <code>X-Api-Key-Secret</code>.
      </p>

      <div className="dc-settings-section">
        <h2 className="dc-settings-h2">Base URL</h2>
        <pre className="dc-codes">http://localhost/api/v1/public</pre>
      </div>

      <div className="dc-settings-section">
        <h2 className="dc-settings-h2">Authentication</h2>
        <p className="dc-sub" style={{ marginBottom: "0.75rem" }}>
          For all endpoints below send header:
        </p>
        <pre className="dc-codes">X-Api-Key-Secret: &lt;YOUR_SECRET_KEY&gt;</pre>
      </div>

      <div className="dc-settings-section">
        <h2 className="dc-settings-h2">1) POST /device-challenge</h2>
        <p className="dc-sub" style={{ marginBottom: "0.75rem" }}>
          Starts login check by fingerprint. Returns either direct pass (`status=200`) or a challenge (`status=202`).
        </p>
        <pre className="dc-codes">{SAMPLE_BODY_CHALLENGE}</pre>
      </div>

      <div className="dc-settings-section">
        <h2 className="dc-settings-h2">2) POST /device-register</h2>
        <p className="dc-sub" style={{ marginBottom: "0.75rem" }}>
          Binds device fingerprint to user and returns `device_id` + challenge.
        </p>
        <pre className="dc-codes">{SAMPLE_BODY_REGISTER}</pre>
      </div>

      <div className="dc-settings-section">
        <h2 className="dc-settings-h2">3) POST /device-verify</h2>
        <p className="dc-sub" style={{ marginBottom: "0.75rem" }}>
          Verifies challenge signature and returns authentication result.
        </p>
        <pre className="dc-codes">{SAMPLE_BODY_VERIFY}</pre>
      </div>

      <div className="dc-settings-section">
        <h2 className="dc-settings-h2">Quick cURL</h2>
        <pre className="dc-codes">{`curl.exe -s http://localhost/api/v1/public/device-challenge \\
  -H "X-Api-Key-Secret: <YOUR_SECRET_KEY>" \\
  -H "Content-Type: application/json" \\
  -d "{\\"app_id\\":\\"demo\\",\\"email\\":\\"buyer@example.com\\",\\"fingerprint\\":\\"fp-demo-1\\"}"`}</pre>
      </div>

      <p className="dc-sub" style={{ marginTop: "1rem" }}>
        Полная OpenAPI-спецификация (все эндпоинты, ошибки):{" "}
        <code>docs/api/swagger.yaml</code> в репозитории — откройте в{" "}
        <a href="https://editor.swagger.io/" target="_blank" rel="noreferrer">
          Swagger Editor
        </a>
        .
      </p>

      <p className="dc-hero-links">
        <Link to="/app/api-keys">Get API key</Link>
        {" · "}
        <Link to="/app/settings">Back to settings</Link>
      </p>
    </div>
  );
}
