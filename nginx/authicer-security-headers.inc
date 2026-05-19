# Included from server/location blocks. Requires $authicer_csp_core + $authicer_csp_https (csp-policy.conf).
# Toggle enforcement: comment Report-Only, uncomment Content-Security-Policy.

add_header X-Frame-Options "SAMEORIGIN" always;
add_header X-Content-Type-Options "nosniff" always;
add_header Referrer-Policy "strict-origin-when-cross-origin" always;
add_header Permissions-Policy "geolocation=()" always;
# SOP-related: isolate top-level window from cross-origin documents (window.opener).
add_header Cross-Origin-Opener-Policy "same-origin" always;

# Report-Only: violations appear in DevTools Console, page still works.
# add_header Content-Security-Policy-Report-Only $authicer_csp always;

# After Report-Only is clean, swap the two CSP lines above (enforce blocks violations).
add_header Content-Security-Policy "$authicer_csp_core$authicer_csp_https" always;
