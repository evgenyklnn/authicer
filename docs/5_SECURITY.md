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

### Транспорт и HTTP-заголовки (Nginx)

- `X-Frame-Options: SAMEORIGIN`
- `X-Content-Type-Options: nosniff`
- `X-XSS-Protection: 1; mode=block`
- `Referrer-Policy: strict-origin-when-cross-origin`
- Проксирование `X-Forwarded-For` / `X-Real-IP` для корректного IP в сессиях и rate limit

> TLS в compose закомментирован (`443`); для production необходимо включить HTTPS на reverse proxy.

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

1. Включить HTTPS и HSTS на внешнем балансировщике.
2. Ограничить доступ к порту `8000` backend (оставить только Nginx :443/:80).
3. Регулярно обновлять образы `postgres`, `redis`, `python`, `nginx`.
4. Настроить централизованный сбор логов по `X-Request-Id`.
5. Экспортировать OpenAPI из работающего стенда и хранить в `docs/api/` для ревью (см. `docs/api/README.md`).
