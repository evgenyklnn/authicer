const crypto = require('crypto');
const { AuthicerIdpError } = require('./errors');

/**
 * Client for Authicer OAuth IDP (device fingerprint register / verify).
 *
 * Security contract:
 * - `register` MUST be started only for an already authenticated user in App B.
 * - `verify` MAY be started from the login page (before session exists).
 */
class AuthicerIdp {
  /**
   * @param {object} options
   * @param {string} options.baseUrl - Authicer public origin, e.g. https://authicer.example.com
   * @param {string} options.clientId
   * @param {string} options.clientSecret - server-side only
   * @param {string} options.redirectUri - exact match with OAuth app registration
   */
  constructor(options) {
    if (!options?.baseUrl?.trim()) {
      throw new AuthicerIdpError('CONFIG', 'baseUrl is required');
    }
    if (!options?.clientId?.trim()) {
      throw new AuthicerIdpError('CONFIG', 'clientId is required');
    }
    if (!options?.clientSecret?.trim()) {
      throw new AuthicerIdpError('CONFIG', 'clientSecret is required');
    }
    if (!options?.redirectUri?.trim()) {
      throw new AuthicerIdpError('CONFIG', 'redirectUri is required');
    }

    this.baseUrl = String(options.baseUrl).replace(/\/+$/, '');
    this.apiUrl = `${this.baseUrl}/api/v1`;
    this.clientId = String(options.clientId).trim();
    this.clientSecret = String(options.clientSecret).trim();
    this.redirectUri = String(options.redirectUri).trim();
  }

  static generateState() {
    return crypto.randomUUID();
  }

  /**
   * Build Authicer SPA consent URL (browser redirect).
   */
  buildConsentUrl({ login, intent, state }) {
    if (!login?.trim()) {
      throw new AuthicerIdpError('VALIDATION', 'login is required');
    }
    if (intent !== 'register' && intent !== 'verify') {
      throw new AuthicerIdpError('VALIDATION', "intent must be 'register' or 'verify'");
    }
    const url = new URL(`${this.baseUrl}/idp/consent`);
    url.searchParams.set('client_id', this.clientId);
    url.searchParams.set('redirect_uri', this.redirectUri);
    url.searchParams.set('login', login.trim());
    url.searchParams.set('intent', intent);
    if (state) {
      url.searchParams.set('state', state);
    }
    return url.toString();
  }

  /**
   * Start register flow — call ONLY when App B has authenticated the user.
   */
  beginRegister({ login, state = AuthicerIdp.generateState() }) {
    return {
      intent: 'register',
      state,
      login: login.trim(),
      consentUrl: this.buildConsentUrl({ login, intent: 'register', state }),
    };
  }

  /**
   * Start verify flow — typically from the login page.
   */
  beginVerify({ login, state = AuthicerIdp.generateState() }) {
    return {
      intent: 'verify',
      state,
      login: login.trim(),
      consentUrl: this.buildConsentUrl({ login, intent: 'verify', state }),
    };
  }

  validateState(sessionState, queryState) {
    if (!sessionState || !queryState || sessionState !== queryState) {
      throw new AuthicerIdpError('STATE_MISMATCH', 'Invalid or missing OAuth state (CSRF).');
    }
  }

  /**
   * Exchange one-time authorization code (server-to-server).
   */
  async exchangeCode(code) {
    const res = await fetch(`${this.apiUrl}/idp/exchange`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        client_id: this.clientId,
        client_secret: this.clientSecret,
        code: String(code).trim(),
      }),
    });

    const text = await res.text();
    let data = null;
    if (text) {
      try {
        data = JSON.parse(text);
      } catch {
        throw new AuthicerIdpError('EXCHANGE', `Non-JSON response (${res.status})`);
      }
    }

    if (!res.ok) {
      const msg = data?.error?.message || `Exchange failed (${res.status})`;
      throw new AuthicerIdpError(data?.error?.code || 'EXCHANGE', msg);
    }

    return data;
  }

  /**
   * Express middleware: block register unless user is authenticated in App B.
   * @param {object} options
   * @param {(req) => boolean} options.isAuthenticated
   * @param {(req, res) => void} [options.onUnauthenticated]
   */
  requireAuthenticated(options) {
    const isAuthenticated = options?.isAuthenticated;
    if (typeof isAuthenticated !== 'function') {
      throw new AuthicerIdpError('CONFIG', 'isAuthenticated(req) is required');
    }
    return (req, res, next) => {
      if (!isAuthenticated(req)) {
        if (typeof options.onUnauthenticated === 'function') {
          return options.onUnauthenticated(req, res);
        }
        return res.status(401).send('Authentication required to register a device.');
      }
      return next();
    };
  }

  /**
   * Create Express router: register (auth), verify (public), callback (public).
   *
   * @param {object} hooks
   * @param {(req) => boolean} hooks.isAuthenticated
   * @param {(req) => string|null} hooks.getLogin - external login for authenticated user
   * @param {(req) => string} hooks.getVerifyLogin - login hint on verify (e.g. from query/body)
   * @param {(req, res, { state, intent }) => void} hooks.saveState
   * @param {(req) => string|null} hooks.loadState
   * @param {(req) => void} [hooks.clearState]
   * @param {(req, res, result) => void|Promise<void>} hooks.onExchange
   * @param {typeof import('express')} hooks.express - pass host app's `require('express')`
   */
  createExpressRouter(hooks) {
    const express = hooks.express;
    if (!express?.Router) {
      throw new AuthicerIdpError(
        'CONFIG',
        'hooks.express is required — pass require("express") from your application.',
      );
    }
    const router = express.Router();
    const self = this;

    router.get(
      '/register',
      self.requireAuthenticated({
        isAuthenticated: hooks.isAuthenticated,
        onUnauthenticated: hooks.onUnauthenticated,
      }),
      (req, res) => {
        const login = hooks.getLogin(req);
        if (!login?.trim()) {
          return res.status(400).send('Cannot resolve user login for device registration.');
        }
        const { state, consentUrl } = self.beginRegister({ login });
        hooks.saveState(req, res, { state, intent: 'register' });
        res.redirect(consentUrl);
      },
    );

    router.get('/verify', (req, res) => {
      const login = hooks.getVerifyLogin(req);
      if (!login?.trim()) {
        return res.status(400).send('Login is required for device verification.');
      }
      const { state, consentUrl } = self.beginVerify({ login });
      hooks.saveState(req, res, { state, intent: 'verify' });
      res.redirect(consentUrl);
    });

    router.post('/device-verify-start', (req, res) => {
      const resolve =
        typeof hooks.getVerifyLoginFromPost === 'function'
          ? hooks.getVerifyLoginFromPost
          : (r) => {
              const names = hooks.loginParamNames || ['login', 'username', 'email'];
              for (let i = 0; i < names.length; i += 1) {
                const v = String(r.body?.[names[i]] || '').trim();
                if (v) return v;
              }
              return '';
            };
      const login = resolve(req);
      if (!login) {
        if (typeof hooks.onVerifyLoginMissing === 'function') {
          return hooks.onVerifyLoginMissing(req, res);
        }
        return res.status(400).send('Login is required before device sign-in.');
      }
      return res.redirect(`verify?login=${encodeURIComponent(login)}`);
    });

    router.get('/callback', async (req, res, next) => {
      try {
        const code = req.query.code;
        const state = req.query.state;
        const expected = hooks.loadState(req);
        self.validateState(expected, state);
        if (typeof hooks.clearState === 'function') {
          hooks.clearState(req);
        }
        const result = await self.exchangeCode(code);
        await hooks.onExchange(req, res, result);
      } catch (err) {
        next(err);
      }
    });

    return router;
  }
}

module.exports = { AuthicerIdp };
