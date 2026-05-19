# Nginx configuration

| File | Use |
|------|-----|
| `default.prod.conf` | HTTPS production (`authicer.waslab.top`) |
| `default.dev.conf` | Local Docker (HTTP :8080) |
| `csp-policy.conf` | CSP: `$authicer_csp_core` + `$authicer_csp_https` (HTTPS only) |
| `authicer-security-headers.inc` | Shared security headers (include in server + locations) |

## CSP rollout

1. Deploy with `Content-Security-Policy-Report-Only` (default in `authicer-security-headers.inc`).
2. Open the site, use main flows; check **DevTools → Console** for CSP violations.
3. When clean, edit `authicer-security-headers.inc`: switch to `Content-Security-Policy` (enforce).
4. Redeploy nginx config only: `docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d frontend`.

Mount in `docker-compose.prod.yml`:

- `nginx/default.prod.conf` → `/etc/nginx/conf.d/default.conf`
- `nginx/csp-policy.conf` → `/etc/nginx/conf.d/csp-policy.conf`
- `nginx/authicer-security-headers.inc` → `/etc/nginx/authicer-security-headers.inc` (не в `conf.d/` — только через `include`)
