/**
 * Authicer IDP — standard UI hooks for App B (login + settings).
 *
 * Requires backend routes from authicer-idp (Express router or Django app).
 *
 *   <script src="/static/authicer-idp-embed.js"
 *           data-mount="/auth/authicer"></script>
 *
 * Login page (inside existing form):
 *   <button type="submit" data-authicer-device-login
 *           data-login-field="login">Sign in with device</button>
 *
 * Settings (authenticated):
 *   <a href="#" data-authicer-register>Register device</a>
 */
(function (global) {
  'use strict';

  function mountPath() {
    var scripts = document.getElementsByTagName('script');
    for (var i = 0; i < scripts.length; i += 1) {
      var el = scripts[i];
      if ((el.src || '').indexOf('authicer-idp-embed.js') !== -1) {
        return (el.getAttribute('data-mount') || '/auth/authicer').replace(/\/+$/, '');
      }
    }
    return '/auth/authicer';
  }

  function routes() {
    var base = mountPath();
    return {
      register: base + '/register',
      verify: base + '/verify',
      callback: base + '/callback',
      deviceVerifyStart: base + '/device-verify-start',
    };
  }

  function findForm(button) {
    var formId = button.getAttribute('data-login-form');
    if (formId) {
      return document.getElementById(formId) || document.querySelector(formId);
    }
    return button.closest('form');
  }

  function loginFieldName(button) {
    return button.getAttribute('data-login-field') || 'login';
  }

  function init() {
    var r = routes();

    document.querySelectorAll('[data-authicer-device-login]').forEach(function (btn) {
      var form = findForm(btn);
      if (!form) {
        console.warn('[authicer-idp] data-authicer-device-login: form not found');
        return;
      }
      btn.setAttribute('type', 'submit');
      btn.setAttribute('formaction', r.deviceVerifyStart);
      btn.setAttribute('formmethod', 'post');
      var field = loginFieldName(btn);
      if (!form.querySelector('[name="' + field + '"]')) {
        var names = (btn.getAttribute('data-login-field-fallback') || 'username,email').split(',');
        for (var i = 0; i < names.length; i += 1) {
          if (form.querySelector('[name="' + names[i].trim() + '"]')) {
            btn.setAttribute('data-login-field', names[i].trim());
            break;
          }
        }
      }
    });

    document.querySelectorAll('[data-authicer-register]').forEach(function (el) {
      el.setAttribute('href', r.register);
      if (el.tagName === 'BUTTON') {
        el.onclick = function () {
          global.location.href = r.register;
        };
      }
    });
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }

  global.AuthicerIdpEmbed = { routes: routes, mountPath: mountPath };
})(typeof window !== 'undefined' ? window : this);
