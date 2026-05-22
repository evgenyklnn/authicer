# Формат ошибок API

```json
{
  "error": {
    "code": "STABLE_CODE",
    "message": "Human-readable message",
    "requestId": "uuid"
  }
}
```

Ответ всегда содержит заголовок `X-Request-Id` (тот же идентификатор, что в `requestId`).

## Базовые коды платформы

- `VALIDATION_ERROR` (`400`) — ошибки Pydantic/FastAPI валидации входа.
- `HTTP_<status>` — стандартный HTTPException, проброшенный как унифицированная ошибка.
- `RATE_LIMIT_EXCEEDED` (`429`) — сработал rate-limit middleware.
- `PAYLOAD_TOO_LARGE` (`413`) — превышен размер upload payload.
- `UNSUPPORTED_MEDIA_TYPE` (`415`) — неподдерживаемый MIME type.

## OAuth IDP (`/api/v1/idp/*`, `/api/v1/me/oauth-apps`)

| Code | HTTP | Где встречается |
|---|---:|---|
| `IDP_APP_NOT_FOUND` | 404 | управление приложениями (`/me/oauth-apps`) |
| `IDP_APP_REVOKED` | 403/409 | revoked `client_id` (consent/exchange/update) |
| `IDP_INVALID_CLIENT` | 400/401 | неизвестный `client_id` или невалидный `client_secret` |
| `IDP_INVALID_REDIRECT_URI` | 400 | `redirect_uri` вне allow-list приложения |
| `IDP_INVALID_CODE` | 400/404 | неизвестный или незавершённый authorization code |
| `IDP_CODE_EXPIRED` | 410 | authorization code или `request_id` истёк |
| `IDP_CODE_ALREADY_REDEEMED` | 409 | повторный exchange или finalize одного кода |
| `IDP_CONSENT_DENIED` | 400 | пользователь отказался на consent-странице |

## Полный список кодов из backend

Ниже перечислены все `error.code`, которые сейчас используются в backend-коде проекта.

| Code | HTTP | Где встречается |
|---|---:|---|
| `AVATAR_NOT_FOUND` | 404 | `GET/DELETE /me/avatar` |
| `CHALLENGE_NOT_FOUND` | 400 | fingerprint verify |
| `DEVICE_NOT_FOUND` | 401/404 | fingerprint flows |
| `FORBIDDEN` | 403 | role check, foreign device delete |
| `INVALID_AUTH` | 401 | bearer header parsing (keys/fingerprint) |
| `INVALID_BAN_TIME` | 400 | admin ban |
| `INVALID_CREDENTIALS` | 401 | login, change password |
| `INVALID_ID` | 400 | fingerprint register ids |
| `INVALID_RECOVERY_CODE` | 401 | TOTP recovery/disable |
| `INVALID_SIGNATURE` | 401 | fingerprint signature verify |
| `INVALID_STATE` | 400 | fingerprint device state |
| `INVALID_TOKEN` | 401 | token parsing/validation |
| `INVALID_TOTP_CODE` | 401 | TOTP verify |
| `INVALID_USER_ID` | 400 | admin incidents filter |
| `KEY_NOT_FOUND` | 404 | API key revoke |
| `OAUTH_DENIED` | 400 | oauth callback |
| `OAUTH_EMAIL_REQUIRED` | 400 | oauth userinfo/email |
| `OAUTH_INVALID_STATE` | 400 | oauth state decode |
| `OAUTH_MISSING_PARAMS` | 400 | oauth callback |
| `OAUTH_NOT_CONFIGURED` | 503 | oauth config missing |
| `OAUTH_PROVIDER_DISABLED` | 400 | oauth client config missing |
| `OAUTH_TOKEN_EXCHANGE_FAILED` | 502 | oauth code exchange |
| `OAUTH_UNKNOWN_PROVIDER` | 404 | oauth provider dispatch |
| `OAUTH_USERINFO_FAILED` | 502 | oauth profile/email fetch |
| `PASSWORD_REUSE` | 400 | password change |
| `SERVER_ERROR` | 500 | internal service failures |
| `SESSION_NOT_FOUND` | 404 | `/me/sessions/{id}/revoke` |
| `TARGET_USER_NOT_FOUND` | 404 | admin user operations |
| `TOTP_ALREADY_SETUP` | 409 | totp setup |
| `TOTP_NOT_SETUP` | 400 | totp verify/recover/disable |
| `UNAUTHORIZED` | 401 | auth/session validation |
| `USER_ALREADY_ACTIVE` | 409 | admin unban |
| `USER_ALREADY_BANNED` | 409 | admin ban |
| `USER_ALREADY_EXISTS` | 409 | registration/fingerprint dup |
| `USER_BANNED` | 403 | ban guard |
| `USER_INACTIVE` | 403 | oauth inactive account |
| `USER_NOT_FOUND` | 400/401/404 | user lookup failures |

## Комментарии по неоднозначным кодам

- Некоторые коды используются с разными HTTP статусами в разных сервисах (например, `USER_NOT_FOUND`, `DEVICE_NOT_FOUND`).
- Для новых endpoint-ов рекомендуется придерживаться одного статуса на код, чтобы упростить клиентскую обработку.
- Подробный контракт endpoint-ов см. в `backend/docs/api-reference.md`.
