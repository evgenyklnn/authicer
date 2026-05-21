/*
 * Authicer device-authentication button.
 *
 * Embed in App B with:
 *
 *   <script src="https://authicer.example.com/static/authicer-button.js"
 *           data-base-url="https://authicer.example.com"></script>
 *   <div id="authicer-target"></div>
 *   <script>
 *     AuthicerButton.render('#authicer-target', {
 *       clientId: 'app_xxxxxxxxxxxxxxxx',
 *       login: 'user@example.com',
 *       intent: 'verify',             // login page only — use 'register' ONLY in authenticated settings UI
 *       redirectUri: 'https://app-b.example.com/auth/authicer/callback',
 *       label: 'Register device'      // optional
 *     });
 *   </script>
 *
 * After the user finishes on Authicer, the browser is redirected to
 * `redirectUri?code=<one-time>&state=<echoed>`. App B's backend then exchanges
 * the code via POST /api/v1/idp/exchange using its Client Secret.
 */
(function (global) {
  "use strict";

  function resolveBaseUrl() {
    var current;
    var scripts = document.getElementsByTagName("script");
    for (var i = 0; i < scripts.length; i += 1) {
      var src = scripts[i].src || "";
      if (src.indexOf("authicer-button.js") !== -1) {
        current = scripts[i];
        break;
      }
    }
    if (current && current.getAttribute("data-base-url")) {
      return current.getAttribute("data-base-url").replace(/\/+$/, "");
    }
    if (current && current.src) {
      try {
        var u = new URL(current.src);
        return u.origin;
      } catch (_) {
        return "";
      }
    }
    return "";
  }

  function randomState() {
    if (global.crypto && typeof global.crypto.randomUUID === "function") {
      return global.crypto.randomUUID();
    }
    var arr = new Uint8Array(16);
    if (global.crypto && global.crypto.getRandomValues) {
      global.crypto.getRandomValues(arr);
    } else {
      for (var i = 0; i < arr.length; i += 1) {
        arr[i] = Math.floor(Math.random() * 256);
      }
    }
    return Array.prototype.map
      .call(arr, function (b) {
        return ("0" + b.toString(16)).slice(-2);
      })
      .join("");
  }

  function defaultLabel(intent) {
    if (intent === "verify") return "Authenticate by device";
    return "Register device";
  }

  function buildConsentUrl(baseUrl, options) {
    var url = new URL(baseUrl + "/idp/consent");
    url.searchParams.set("client_id", options.clientId);
    url.searchParams.set("login", options.login);
    url.searchParams.set("intent", options.intent);
    url.searchParams.set("redirect_uri", options.redirectUri);
    if (options.state) {
      url.searchParams.set("state", options.state);
    }
    return url.toString();
  }

  function applyStyles(btn) {
    btn.style.display = "inline-flex";
    btn.style.alignItems = "center";
    btn.style.justifyContent = "center";
    btn.style.padding = "0.55rem 1rem";
    btn.style.fontWeight = "600";
    btn.style.fontSize = "0.95rem";
    btn.style.borderRadius = "8px";
    btn.style.border = "1px solid #1d4ed8";
    btn.style.background = "#1d4ed8";
    btn.style.color = "#fff";
    btn.style.cursor = "pointer";
  }

  var AuthicerButton = {
    /**
     * Render a button into `target` that starts the Authicer device-auth flow.
     *
     * @param {string|Element} target  CSS selector or element to mount into.
     * @param {Object} options
     * @param {string} options.clientId      Authicer Client ID.
     * @param {string} options.login         External login identifier of the user.
     * @param {('register'|'verify')} options.intent
     * @param {string} options.redirectUri   Where Authicer should redirect after consent.
     * @param {string} [options.state]       Optional CSRF token; if omitted, a random one is generated and stored in sessionStorage.
     * @param {string} [options.label]       Override button label.
     * @param {string} [options.baseUrl]     Override Authicer origin (otherwise derived from script src).
     * @param {string} [options.loginInput]  CSS selector for login field (e.g. "input[name=login]") — value read on click.
     * @param {boolean} [options.styled=true]  Apply default styling.
     * @returns {HTMLButtonElement|null}
     */
    render: function (target, options) {
      if (!options || !options.clientId || !options.intent || !options.redirectUri) {
        throw new Error(
          "AuthicerButton.render: clientId, intent and redirectUri are required.",
        );
      }
      if (!options.login && !options.loginInput) {
        throw new Error(
          "AuthicerButton.render: pass login or loginInput (CSS selector for the login field).",
        );
      }
      if (options.intent !== "register" && options.intent !== "verify") {
        throw new Error("AuthicerButton.render: intent must be 'register' or 'verify'.");
      }
      var baseUrl = (options.baseUrl || resolveBaseUrl() || "").replace(/\/+$/, "");
      if (!baseUrl) {
        throw new Error(
          "AuthicerButton.render: Authicer base URL is not configured. Pass options.baseUrl or set data-base-url on the script tag.",
        );
      }
      var node = typeof target === "string" ? document.querySelector(target) : target;
      if (!node) return null;

      var btn = document.createElement("button");
      btn.type = "button";
      btn.textContent = options.label || defaultLabel(options.intent);
      if (options.styled !== false) {
        applyStyles(btn);
      }
      btn.addEventListener("click", function () {
        var login = (options.login || "").trim();
        if (options.loginInput) {
          var input = document.querySelector(options.loginInput);
          if (input) login = (input.value || "").trim();
        }
        if (!login) {
          throw new Error("AuthicerButton: login is empty. Enter username/email first.");
        }
        var state = options.state || randomState();
        try {
          sessionStorage.setItem("authicer_idp_state", state);
          sessionStorage.setItem("authicer_idp_login", login);
        } catch (_) {
          /* sessionStorage not available */
        }
        var url = buildConsentUrl(baseUrl, {
          clientId: options.clientId,
          login: login,
          intent: options.intent,
          redirectUri: options.redirectUri,
          state: state,
        });
        global.location.assign(url);
      });
      node.appendChild(btn);
      return btn;
    },

    /**
     * Pop the previously stored CSRF state from sessionStorage.
     * Call on the App B callback page and compare to `?state=` from the URL.
     */
    consumeState: function () {
      try {
        var value = sessionStorage.getItem("authicer_idp_state");
        sessionStorage.removeItem("authicer_idp_state");
        return value;
      } catch (_) {
        return null;
      }
    },
  };

  global.AuthicerButton = AuthicerButton;
})(typeof window !== "undefined" ? window : this);
