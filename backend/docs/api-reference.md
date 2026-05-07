# Backend API Reference

Base URL: `/api/v1`  
Error format: see `backend/docs/api-errors.md`.

## Authentication (`/auth`)

### `POST /auth/register`
- Auth: no
- Body:
  - `email: string (email)`
  - `password: string (8..128, must contain letter and digit)`
- Response `201`:
  - `id: uuid`
  - `email: string`

### `POST /auth/login`
- Auth: no
- Body:
  - `email: string (email)`
  - `password: string`
- Response `200`:
  - `access_token: string`
  - `token_type: "bearer" | "refresh"`
- Side effects:
  - For `token_type="bearer"` sets `authicer_access` and `authicer_refresh` cookies.
  - For `token_type="refresh"` (2FA flow) returns temporary token in body, cookies are not set yet.

### `POST /auth/refresh`
- Auth: cookie `authicer_refresh`
- Body: none
- Response `204` (empty)
- Side effects: rotates access cookie (`authicer_access`).

### `POST /auth/logout`
- Auth: optional cookie `authicer_refresh`
- Body: none
- Response `204` (empty)
- Side effects: revokes session by refresh token and clears auth cookies.

## OAuth (`/auth/oauth`)

### `GET /auth/oauth/{provider}/authorize`
- Auth: no
- Response `302` redirect to provider authorize URL.

### `GET /auth/oauth/callback`
- Auth: no
- Query:
  - success: `code`, `state`
  - error path: `error`, `error_description?`
- Response `302` redirect to frontend success URL with hash params:
  - `access_token`
  - `token_type=bearer`
- Side effects: creates server session and sets auth cookies.

## TOTP (`/auth`)

### `POST /auth/totp-setup`
- Auth: no header; token is in body
- Body:
  - `access_token: string`
- Response `200`:
  - `totp_url: string`
  - `refresh_token: string`
  - `token_type: "refresh"`
  - `reserve_codes: string[]`

### `POST /auth/totp-verify`
- Auth: no header; token is in body
- Body:
  - `refresh_token: string`
  - `code: string`
- Response `200`:
  - `access_token: string`
  - `token_type: "bearer"`
- Side effects: creates server session and sets auth cookies.

### `POST /auth/totp-recover`
- Auth: no header; token is in body
- Body:
  - `refresh_token: string`
  - `recovery_code: string`
- Response `200`:
  - `access_token: string`
  - `token_type: "bearer"`
  - `totp_enabled: boolean`
- Side effects: creates server session and sets auth cookies.

### `POST /auth/totp-disable`
- Auth: no header; token is in body
- Body:
  - `access_token: string`
  - `recovery_code: string`
- Response `200` (empty JSON/null body by framework).

## Fingerprint / Device auth (`/auth`)

### `POST /auth/device-challenge`
- Auth: no
- Body:
  - `app_id: string`
  - `email: string`
  - `fingerprint: string`
- Response `200`:
  - `status: "200" | "202"`
  - `device_id: string | null`
  - `token: string | null`
  - `challenge: string | null`
- Notes:
  - `status="200"` means device login passed immediately; session cookies are set.
  - `status="202"` means signature challenge is required.

### `POST /auth/device-verify`
- Auth: no
- Body:
  - `device_id: string`
  - `signature: string`
  - `key_id?: string`
- Response `200`:
  - `status: "200"`
  - `token: string`
- Side effects: creates server session and sets auth cookies.

### `POST /auth/device-register`
- Auth: no bearer header in endpoint itself (uses body user/key ids)
- Body:
  - `user_id: string`
  - `app_id: string`
  - `fingerprint: string`
  - `key_id: string`
- Response `200`:
  - `status: string`
  - `device_id: uuid | null`
  - `challenge: string | null`

### `GET /auth/devices`
- Auth: `Authorization: Bearer <access_token>`
- Response `200`:
  - `status: string`
  - `devices: DeviceOut[]`

### `DELETE /auth/devices/{devices_id}`
- Auth: `Authorization: Bearer <access_token>`
- Response `200`:
  - `status: string`
  - `message: string`

## Current user (`/me`)

### `GET /me`
- Auth: access cookie or `Authorization: Bearer`
- Response `200`:
  - `id: uuid`
  - `email: string`
  - `role: string`
  - `is_active: boolean`
  - `two_factor_enabled: boolean`
  - `avatar_url: string | null`

### `POST /me/password`
- Auth: access cookie or `Authorization: Bearer`
- Body:
  - `current_password: string`
  - `new_password: string`
- Response `204`.

### `POST /me/avatar`
- Auth: access cookie or `Authorization: Bearer`
- Content type: `multipart/form-data` with `file`
- Response `204`.

### `GET /me/avatar`
- Auth: access cookie or `Authorization: Bearer`
- Response `200` binary file or `404`.

### `DELETE /me/avatar`
- Auth: access cookie or `Authorization: Bearer`
- Response `204` or `404`.

### `GET /me/sessions`
- Auth: access cookie or `Authorization: Bearer`
- Response `200`:
  - `status: string`
  - `sessions: SessionOut[]`

### `POST /me/sessions/{session_id}/revoke`
- Auth: access cookie or `Authorization: Bearer`
- Response `200`:
  - `status: string`
  - `message: string`

## API keys (`/me`)

### `GET /me/api-keys`
- Auth: `Authorization: Bearer <access_token>`
- Response `200`:
  - `status: string`
  - `keys: ApiKeyOut[]`

### `POST /me/api-keys`
- Auth: `Authorization: Bearer <access_token>`
- Body:
  - `name: string`
- Response `200`:
  - `status: string`
  - `key: ApiKeyOut`
  - `secret_key: string`

### `DELETE /me/api-keys/{key_id}`
- Auth: `Authorization: Bearer <access_token>`
- Response `200`:
  - `status: string`
  - `message: string`

## Admin (`/admin`) — requires admin role

### `POST /admin/users/{target_user_id}/ban`
- Body:
  - `ban_reason: string`
  - `message: string`
  - `time_ban: int`
- Response `201`:
  - `status: string`
  - `message: string`
- Side effects: bans user and revokes active sessions.

### `POST /admin/users/{target_user_id}/unban`
- Body: same as ban
- Response `201`:
  - `status: string`
  - `message: string`

### `POST /admin/users/{target_user_id}/change_right`
- Body: same as ban DTO (reason/message fields are reused)
- Response `201`:
  - `status: string`
  - `message: string`

### `DELETE /admin/users/{target_user_id}`
- Response `200`:
  - `status: string`
  - `message: string`

### `GET /admin/users`
- Response `200`:
  - `users: UserOut[]` (includes session activity fields)

### `POST /admin/users/{target_user_id}/sessions/revoke`
- Response `200`:
  - `status: string`
  - `message: string`
  - `revoked_sessions_count: int`

### `GET /admin/ip-locations`
- Response `200`:
  - `locations: AdminIpLocationOut[]`

### `GET /admin/incidents`
- Query (all optional):
  - `user_id: string`
  - `incident_type: string`
  - `notification_type: string`
  - `limit: int (1..500, default 100)`
- Response `200`:
  - `incidents: AdminIncidentOut[]`

## Utility

### `GET /health`
- Response `200`: `{ "status": "ok" }`

### `GET /` (service root, outside `/api/v1`)
- Response `200`: `{ "service": "authicer", "api": "/api/v1" }`
