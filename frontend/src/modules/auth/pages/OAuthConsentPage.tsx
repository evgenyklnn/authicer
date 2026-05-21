import { useEffect, useMemo, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import FingerprintJS from "@fingerprintjs/fingerprintjs";
import { ApiErrorDisplay } from "@/shared/components/ApiErrorDisplay";
import {
  postIdpAuthorize,
  postIdpConsent,
} from "@/shared/api/idp";
import { getAccessToken } from "@/shared/session";
import type {
  IdpAuthorizeResponse,
  IdpIntent,
} from "@/shared/api/types";

type Stage = "preparing" | "ready" | "submitting" | "redirecting" | "error";

function isValidIntent(value: string | null): value is IdpIntent {
  return value === "register" || value === "verify";
}

export function OAuthConsentPage() {
  const [searchParams] = useSearchParams();
  const isSignedIn = useMemo(() => Boolean(getAccessToken()), []);

  const clientId = searchParams.get("client_id");
  const redirectUri = searchParams.get("redirect_uri");
  const login = searchParams.get("login");
  const intent = searchParams.get("intent");
  const state = searchParams.get("state");

  const [stage, setStage] = useState<Stage>("preparing");
  const [err, setErr] = useState<unknown>(null);
  const [authz, setAuthz] = useState<IdpAuthorizeResponse | null>(null);
  const [linkToAccount, setLinkToAccount] = useState<boolean>(isSignedIn);
  const initialized = useRef(false);

  const validInputs =
    typeof clientId === "string" &&
    clientId.length > 0 &&
    typeof redirectUri === "string" &&
    redirectUri.length > 0 &&
    typeof login === "string" &&
    login.length > 0 &&
    isValidIntent(intent);

  // Kick off /idp/authorize once on mount when query parameters are valid.
  useEffect(() => {
    if (initialized.current) return;
    initialized.current = true;
    if (!validInputs || !isValidIntent(intent)) {
      setErr(new Error("Missing or invalid OAuth IDP redirect parameters."));
      setStage("error");
      return;
    }
    let cancelled = false;
    (async () => {
      try {
        const res = await postIdpAuthorize({
          client_id: clientId,
          redirect_uri: redirectUri,
          login,
          intent,
          state,
        });
        if (cancelled) return;
        setAuthz(res);
        setStage("ready");
      } catch (e) {
        if (cancelled) return;
        setErr(e);
        setStage("error");
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [validInputs, clientId, redirectUri, login, intent, state]);

  // Verify intent auto-submits without explicit consent UI.
  useEffect(() => {
    if (stage !== "ready" || !authz || authz.intent !== "verify") return;
    void runConsent(true);
  }, [stage, authz]);

  async function runConsent(consent: boolean) {
    if (!authz) return;
    setErr(null);
    setStage("submitting");
    try {
      const fp = await FingerprintJS.load();
      const result = await fp.get();
      const fingerprint = result.visitorId;
      const res = await postIdpConsent({
        request_id: authz.request_id,
        fingerprint,
        consent,
        link_to_account: linkToAccount && isSignedIn,
      });
      setStage("redirecting");
      window.location.assign(res.redirect_url);
    } catch (e) {
      setErr(e);
      setStage("error");
    }
  }

  if (!validInputs) {
    return (
      <div className="dc-card">
        <h1>OAuth IDP — invalid request</h1>
        <p className="dc-sub">
          This page expects <code>client_id</code>, <code>redirect_uri</code>,{" "}
          <code>login</code> and <code>intent=register|verify</code> in the URL.
        </p>
        {err ? <ApiErrorDisplay error={err} /> : null}
      </div>
    );
  }

  const appName = authz?.app.name ?? "the third-party application";
  const homepage = authz?.app.homepage_url;

  if (stage === "preparing") {
    return (
      <div className="dc-card">
        <h1>Device authentication</h1>
        <p className="dc-sub">
          <span className="dc-spinner" aria-hidden /> Preparing request…
        </p>
      </div>
    );
  }

  if (stage === "error") {
    return (
      <div className="dc-card">
        <h1>Device authentication</h1>
        <p className="dc-sub">
          The request could not be completed. Close this tab and return to {appName}.
        </p>
        {err ? <ApiErrorDisplay error={err} /> : null}
      </div>
    );
  }

  if (intent === "verify") {
    return (
      <div className="dc-card">
        <h1>Verifying device</h1>
        <p className="dc-sub">
          Confirming your device for <strong>{appName}</strong>…
        </p>
        <p className="dc-sub" aria-live="polite">
          <span className="dc-spinner" aria-hidden /> Please wait.
        </p>
        {err ? <ApiErrorDisplay error={err} /> : null}
      </div>
    );
  }

  const submitting = stage === "submitting" || stage === "redirecting";

  return (
    <div className="dc-card">
      <h1>Register device</h1>
      <p className="dc-sub">
        Application <strong>{appName}</strong>
        {homepage ? (
          <>
            {" "}(
            <a href={homepage} target="_blank" rel="noopener noreferrer">
              {homepage}
            </a>
            )
          </>
        ) : null}{" "}
        is asking to register your device fingerprint for the account{" "}
        <code className="dc-key-table__mono">{authz?.external_login ?? login}</code>.
      </p>
      <p className="dc-sub">
        Your fingerprint stays on Authicer; the third-party application will only learn
        whether your device matches a previously registered one when you sign in.
      </p>

      {isSignedIn ? (
        <label className="dc-field" style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
          <input
            type="checkbox"
            checked={linkToAccount}
            onChange={(e) => setLinkToAccount(e.target.checked)}
            disabled={submitting}
          />
          Link this device fingerprint to my Authicer account
        </label>
      ) : null}

      {err ? <ApiErrorDisplay error={err} /> : null}

      <div className="dc-row" style={{ marginTop: "1rem", gap: "0.5rem" }}>
        <button
          type="button"
          className="dc-btn dc-btn-primary"
          disabled={submitting}
          onClick={() => void runConsent(true)}
        >
          {submitting ? <span className="dc-spinner" aria-hidden /> : null}
          {submitting ? "Registering…" : "Continue"}
        </button>
        <button
          type="button"
          className="dc-btn dc-btn-ghost"
          disabled={submitting}
          onClick={() => void runConsent(false)}
        >
          Cancel
        </button>
      </div>
    </div>
  );
}
