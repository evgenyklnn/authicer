# Описание мер обеспечения безопасности системы

> Меры безопасности **Authicer** в соответствии с нефункциональными требованиями SRS (`docs/1_SRS.md`).

## Обеспечение безопасности интерфейсов взаимодействия с системой

### Аутентификация и сессии

- **Пароли:** хэширование bcrypt; cost настраивается `BCRYPT_ROUNDS` (по умолчанию 12).
- **JWT:** подпись `HS256`, секрет `JWT_SECRET_KEY`; срок access — `JWT_EXPIRE_MINUTES`.
- **Refresh-токены:** хранятся в БД только в виде хэша (`user_sessions.refresh_token_hash`); cookie `authicer_refresh` — HTTP-only; ротация access через `/auth/refresh`.
- **Выход и бан:** logout и admin ban отзывают сессии (`revoked_at`).
- **Login:** единый ответ при неверном email/пароле (`INVALID_CREDENTIALS`) — снижение риска перечисления учёток.

### Двухфакторная аутентификация (TOTP)

- Секрет TOTP и recovery codes хранятся в записи пользователя; вход с 2FA — отдельный шаг после пароля.
- Резервные коды одноразовые; при восстановлении старые коды инвалидируются по логике сервиса.

### OAuth2

- State-параметр с ограниченным временем жизни (`oauth_state_expire_minutes`).
- Callback принимает только настроенный `OAUTH_CALLBACK_URL`.
- Ошибки провайдера маппятся в коды `OAUTH_*` без утечки внутренних деталей в production-ответах.

### Device fingerprint и API keys

- Fingerprint хранится как хэш (`fingerprint_hash`), не в открытом виде.
- Вход по устройству: challenge с TTL, флаг `used` — защита от повторного использования.
- API key: Ed25519; секрет показывается **один раз** при создании; отзыв через `revoked_at`.
- Публичные эндпоинты `/api/v1/public/*` требуют валидный API key в заголовке авторизации.

### Authicer как OAuth IDP (`/api/v1/idp/*`, `/api/v1/me/oauth-apps`)

Authicer выступает identity-провайдером для сторонних приложений (App B), предоставляя
risk-факторную проверку через отпечаток устройства. Подробная инструкция —
[`docs/api/oauth-idp.md`](api/oauth-idp.md).

| Контроль | Реализация |
|----------|------------|
| `client_secret` | bcrypt-хэш в `oauth_idp_apps.client_secret_hash`; в plaintext выдаётся **один раз** при создании или ротации (`POST /me/oauth-apps`, `.../secret/rotate`). |
| `redirect_uri` | Exact-match по списку `oauth_idp_apps.redirect_uris`; любые отклонения → `IDP_INVALID_REDIRECT_URI`. |
| `state` | Echo-параметр; App B обязано проверять его на callback (CSRF). Виджет `authicer-button.js` генерирует случайный `state` и хранит в `sessionStorage`. |
| Одноразовые `code` | TTL `IDP_CODE_TTL_SECONDS` (по умолчанию 300 с); в БД хранится только `sha256(code)`; повторный `exchange` → `IDP_CODE_ALREADY_REDEEMED`. |
| Draft `request_id` | TTL `IDP_REQUEST_TTL_SECONDS` (по умолчанию 600 с) на время между `/idp/authorize` и `/idp/consent`. |
| Изоляция отпечатка | FingerprintJS работает на домене Authicer; App B получает только результат verify (true/false) или подтверждение register. |
| Register только после login в App B | Authicer не знает сессию App B: **приложение Б** обязано вызывать `intent=register` только для аутентифицированного пользователя (настройки / security). Публичная кнопка register на login — уязвимость. См. пакет `authicer-idp`. |
| Анонимная идентичность | Если пользователь не залогинен в Authicer — отпечаток привязывается к `(client_id, external_login)` без `linked_user_id`. При `link_to_account=true` — к `users.id`. |
| Инциденты | При `verify=false` для связанного аккаунта → запись `FINGERPRINT_VERIFICATION_FAILURE` (вес 200) в `incidents`. |
| Server-to-server | `POST /idp/exchange` не использует CORS (вызов с бэкенда App B); никакие cookie/Bearer не требуются. |
| Soft-revoke | `DELETE /me/oauth-apps/{id}` ставит `revoked_at`; все будущие обмены — `IDP_APP_REVOKED`. |

### Авторизация

- Роль `admin` проверяется на всех `/api/v1/admin/*`.
- Пользователь с `ban_until` в будущем — `USER_BANNED` / UI `/banned`.
- Операции над чужими устройствами/ключами — `FORBIDDEN`.

### Rate limiting (Redis)

При `RATE_LIMIT_ENABLED=true` middleware ограничивает частоту запросов (скользящее окно), в т.ч.:

| Группа | Пример лимита |
|--------|----------------|
| `POST /auth/login` | 5 / 60 с |
| `POST /auth/register` | 10 / 60 с |
| OAuth | 30 / 60 с |
| Прочие `/auth/*` | 60 / 60 с |
| `GET /me/*` | 120 / 60 с |
| `/admin/*` | 30 / 60 с |
| Остальное API | 120 / 60 с |

При превышении: HTTP `429`, код `RATE_LIMIT_EXCEEDED`.

### Загрузка файлов

- Аватар: whitelist MIME (`image/jpeg`, `image/png`, `image/webp`), лимит `AVATAR_MAX_BYTES`.
- Ошибки `413` / `415` — единый JSON-формат (`PAYLOAD_TOO_LARGE`, `UNSUPPORTED_MEDIA_TYPE`).

### Same-Origin Policy (SOP)

**SOP нельзя «включить» в `.env`** — это встроенное правило браузера: скрипт с origin A по умолчанию **не читает** данные origin B (другой схема/хост/порт). Отдельного заголовка `Same-Origin-Policy` не существует.

В Authicer SOP усиливается **архитектурой** и связанными механизмами:

| Механизм | Где | Что даёт |
|----------|-----|----------|
| Same-origin API | nginx: SPA и `/api` на одном host | `fetch('/api/...')` — same-origin, CORS не нужен |
| Cookie `SameSite=Lax` | `session_service.py` | Cookie не уходит на cross-site POST с чужих сайтов |
| `HttpOnly` + `Secure` | cookies сессии | JS не читает токен; по HTTPS только при `COOKIE_SECURE=true` или HTTPS OAuth callback |
| CSP `script-src 'self'` | nginx | Чужие скрипты не выполняются на странице |
| `frame-ancestors 'self'` / `X-Frame-Options` | nginx | Страницу нельзя встроить в iframe на evil.com |
| `Cross-Origin-Opener-Policy: same-origin` | nginx | Окно изолировано от `window.opener` на чужих origin |
| **CORS** (опционально) | backend | **Ослабление** SOP только для явно перечисленных partner origin |

**Origin** в Authicer: `http://127.0.0.1` (dev) или `https://authicer.waslab.top` (prod) — и страница, и `/api` под ним.

**Production `.env`:**

```env
COOKIE_SECURE=true
CORS_ENABLED=false
```

CORS включайте только если партнёрский сайт в браузере вызывает ваш API.

**Проверка SOP (cookies):** DevTools → Application → Cookies → `authicer_access`: `SameSite=Lax`, `HttpOnly`, на HTTPS — `Secure`.

### Транспорт и HTTP-заголовки (Nginx)

- `Strict-Transport-Security` (production HTTPS)
- `X-Frame-Options: SAMEORIGIN` (дублирует `frame-ancestors` в CSP)
- `Cross-Origin-Opener-Policy: same-origin` (изоляция `window.opener`)
- `X-Content-Type-Options: nosniff`
- `Referrer-Policy: strict-origin-when-cross-origin`
- `Permissions-Policy` — отключена geolocation
- Проксирование `X-Forwarded-For` / `X-Real-IP` для корректного IP в сессиях и rate limit

### Content Security Policy (CSP)

CSP ограничивает источники скриптов, стилей, `fetch`, iframe и снижает ущерб от XSS.

**Файлы конфигурации:**

| Файл | Назначение |
|------|------------|
| `nginx/csp-policy.conf` | директива `map` → переменная `$authicer_csp` |
| `nginx/authicer-security-headers.inc` | заголовки, включая CSP |
| `nginx/default.prod.conf` / `default.dev.conf` | `include` snippet в server и в `location` с `Cache-Control` |

**Текущий режим:** `Content-Security-Policy-Report-Only` — нарушения видны в DevTools → Console, страница не блокируется.

**Разрешённые источники (prod):**

| Директива | Значения |
|-----------|----------|
| `default-src` | `'self'` |
| `script-src` | `'self'` (бандлы Vite из `/assets/`) |
| `style-src` | `'self'`, `https://fonts.googleapis.com` |
| `font-src` | `'self'`, `https://fonts.gstatic.com`, `data:` |
| `img-src` | `'self'`, `data:`, `blob:` (превью аватара) |
| `media-src` | `'self'` (`/media/cat-dance.mp4`) |
| `connect-src` | `'self'` (`/api/*`), `https://api.ipify.org` |
| `frame-src` | `https://www.openstreetmap.org` (карта в админке) |
| `form-action` | `'self'` (логин; OAuth — редирект с `/api/v1/auth/oauth/...`) |
| `object-src` | `'none'` |
| `upgrade-insecure-requests` | только при `$scheme=https` (не на локальном HTTP) |

**Включение блокирующего CSP:**

1. Открыть сайт, пройти login, OAuth, settings, admin (`/flvby`).
2. Убедиться, что в консоли нет CSP violations.
3. В `nginx/authicer-security-headers.inc` закомментировать `Content-Security-Policy-Report-Only`, раскомментировать `Content-Security-Policy`.
4. Перезапустить frontend: `docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d frontend`.

Подробнее: `nginx/README.md`.

> API (`/api/*`) отдаёт JSON; CSP на HTML-страницах задаётся nginx во frontend-контейнере.

### CORS (Cross-Origin Resource Sharing)

CORS нужен только когда **браузерный JavaScript** на **другом домене** вызывает API (например, виджет партнёра на `https://partner.example` → `https://authicer.waslab.top/api/v1/public/...`).

| Сценарий | Нужен CORS? |
|----------|-------------|
| SPA Authicer через nginx (`/api` same-origin) | Нет |
| `curl`, backend, мобильное приложение | Нет |
| JS на внешнем сайте в браузере | Да |

**Переменные `.env`:**

| Переменная | По умолчанию | Описание |
|------------|--------------|----------|
| `CORS_ENABLED` | `false` | Включить CORS middleware |
| `CORS_ALLOW_ORIGINS` | пусто | Список origin через запятую, без слэша в конце |
| `CORS_ALLOW_CREDENTIALS` | `true` | Разрешить cookie / `Authorization` (нельзя с `*`) |

**Пример для интеграции партнёра:**

```env
CORS_ENABLED=true
CORS_ALLOW_ORIGINS=https://partner.example.com
CORS_ALLOW_CREDENTIALS=true
```

Разрешённые заголовки: `Authorization`, `Content-Type`, `X-Api-Key`, `X-Api-Key-Secret`, `X-Api-Key-Id`. В ответе отдаётся `X-Request-Id`.

После изменения `.env` перезапустите `authicer-backend`. В логах при старте: `cors_enabled origins=[...]`.

### Формат ошибок и трассировка

- Каждый ответ с ошибкой содержит `requestId` и заголовок `X-Request-Id` (UUID) для поиска в логах.
- Справочник кодов: `backend/docs/api-errors.md`.

### Аудит и инциденты

- Таблица `incidents`: тип, вес, уровень уведомления, детали JSON.
- Админ может фильтровать инциденты через API.

## Обеспечение безопасности среды эксплуатации ПО

### Секреты и конфигурация

- Секреты только в `.env` (не коммитить `.env` в git).
- Сменить значения по умолчанию: `JWT_SECRET_KEY`, `POSTGRES_PASSWORD`, `REDIS_PASSWORD`, OAuth client secrets.
- Bootstrap-админ (`SEED_ADMIN_*`) — только для первого развёртывания; в production отключить или сменить пароль после создания.

### База данных

- PostgreSQL в изолированной Docker-сети без публикации порта наружу (по умолчанию в compose).
- Инициализация схемы из read-only mount `db/init.sql`.
- Резервное копирование — ответственность эксплуатации (pg_dump / volume snapshot).

### Контейнеры

- Frontend-контейнер: `cap_drop: ALL` (минимизация capabilities).
- Healthchecks для раннего обнаружения недоступности сервисов.

### Рекомендации для production

1. HTTPS и HSTS включены в `nginx/default.prod.conf`; после проверки Report-Only — включить enforcing CSP.
2. Ограничить доступ к порту `8000` backend (оставить только Nginx :443/:80).
3. Регулярно обновлять образы `postgres`, `redis`, `python`, `nginx`.
4. Настроить централизованный сбор логов по `X-Request-Id`.
5. Экспортировать OpenAPI из работающего стенда и хранить в `docs/api/` для ревью (см. `docs/api/README.md`).
