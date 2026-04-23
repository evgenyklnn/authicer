# Authicer Current State (Backend-focused)

This document describes the project state as observed from the current codebase.

## 1) High-level architecture

- **Backend**: FastAPI app in `backend/app`.
- **Frontend**: Vite + React + TypeScript app in `frontend/`.
- **DB**: PostgreSQL (via `docker-compose.yml`), SQLAlchemy models in `backend/app/models`.
- **API prefix**: `/api/v1` (mounted in `backend/app/main.py`).

## 2) Backend request lifecycle

1. Request enters `backend/app/main.py`.
2. Middleware adds/propagates `X-Request-Id`.
3. Router dispatches through `backend/app/api/v1/router.py`.
4. Dependencies resolve DB session and current user (`backend/app/api/deps.py`).
5. Service layer executes business logic (`backend/app/services/*`).
6. Errors are normalized to:
   - `{ "error": { "code", "message", "requestId" } }`

## 3) Implemented API groups

### Auth / OAuth / TOTP

- `auth.py`: register/login
- `oauth.py`: provider redirect + callback
- `totp.py`: setup / verify / recover / disable

### User settings

- `me.py`:
  - `GET /me`
  - `POST /me/password`
  - `POST /me/avatar`
  - `GET /me/avatar`
  - `DELETE /me/avatar`

### Additional modules already present

- `fingerprint.py` (device challenge/verify/register + list/delete devices)
- `keys.py` (API keys CRUD-like flows)
- `admin.py` (admin actions on users)

## 4) Core backend pieces

- **Config/env**: `backend/app/core/config.py` (loads root `.env` if present)
- **Security**: `backend/app/core/security.py`
  - bcrypt hashing
  - HS256 JWT issue/parse helpers
- **Access checks**: `backend/app/core/user_access.py`
- **Dependencies**: `backend/app/api/deps.py`
  - DB session injection
  - current user from Bearer token

## 5) Data model snapshot

Main model: `User` (`backend/app/models/user.py`) with:

- `id`, `email`, `password_hash`
- `role` (`user`/`admin`)
- `is_active`
- 2FA fields: `two_factor_enabled`, `totp_secret`, `recovery_codes`

Other existing models:

- `device.py`
- `challenge.py`
- `key.py`
- `incident.py`

## 6) Frontend integration (current)

- Routes defined in `frontend/src/app/App.tsx`.
- Shared API clients in `frontend/src/shared/api/`:
  - `auth.ts`, `me.ts`, `fingerprint.ts`, `keys.ts`, `admin.ts`
- Session state in `frontend/src/shared/session.ts`.
- Settings page implemented in `frontend/src/modules/user/pages/SettingsPage.tsx`.
- Video background is used for guest/auth flow; logged-in mode uses regular app shell styling.

## 7) Notable technical debt / risks seen in code

- In-memory login-attempt state and TODO markers in auth/fingerprint services.
- Some broad `except:` blocks reduce error observability.
- Type/signature inconsistencies in a few service functions.
- `recovery_codes` handling can be brittle (stored as text while used as list in service logic).
- Several debug-style prints still exist in backend security/auth paths.
- Admin endpoints include naming/status-code inconsistencies that should be cleaned up.
- Test coverage is currently limited compared to implemented surface.

## 8) Practical next steps

1. Add/expand backend tests for auth/totp/me/fingerprint/admin paths.
2. Normalize model/service typing for `recovery_codes`.
3. Replace broad `except:` with narrower exceptions + structured logging.
4. Audit all admin routes for consistent status codes and naming.
5. Formalize session/device/risk persistence beyond in-memory helpers.

