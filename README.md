# Authicer

**Сервис адаптивной аутентификации и OAuth2 Identity Provider** с входом по паролю,
OAuth (GitHub, Telegram), TOTP и по отпечатку устройства с Ed25519-подписью.

![FastAPI](https://img.shields.io/badge/FastAPI-Python_3.14-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React_18-Vite_%2B_TS-61DAFB?logo=react&logoColor=black)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)
![GitLab CI](https://img.shields.io/badge/GitLab-CI%2FCD-FC6D26?logo=gitlab&logoColor=white)

---

## Возможности

**Аутентификация**
- Email + пароль (bcrypt, политика 8–128 символов), единый ответ `INVALID_CREDENTIALS`
  без перечисления учёток; временный авто-бан после серии неудачных попыток
- OAuth2: **GitHub** и **Telegram** (OIDC), state с TTL
- **TOTP-2FA**: QR-настройка, одноразовые резервные коды, восстановление доступа
- **Адаптивный вход по устройству**: FingerprintJS + API-ключи Ed25519.
  Активное устройство, использовавшееся за последние 24 ч → мгновенный вход;
  иначе — одноразовый challenge с подписью (`device-verify`)
- Серверные сессии: JWT access (`HS256`, `sid`) + refresh-cookie (в БД только хэш),
  просмотр и отзыв активных сессий

**Authicer как OAuth2 IdP для сторонних приложений**
- Authorization flow с одноразовыми `code` (в БД только `sha256`, TTL 300 с),
  exact-match `redirect_uri`, `client_secret` (bcrypt) с ротацией и soft-revoke
- Проверка risk-фактора по отпечатку устройства: стороннее приложение получает
  только результат verify, сам отпечаток не покидает домен Authicer
- Встраиваемый виджет `authicer-button.js`; интеграция — [`docs/api/oauth-idp.md`](docs/api/oauth-idp.md)

**Аккаунт и безопасность**
- API-ключи Ed25519 (секрет показывается один раз), управление устройствами
- Журнал инцидентов с весами и уровнями; email-уведомления при `WARNING`/`CRITICAL`
- Geo-IP (ipwho.is) при регистрации и входе, фиксация входа с нового IP
- Rate limiting на Redis (скользящее окно), единый формат ошибок с `requestId`
- Хранение файлов пользователя (аватары с whitelist MIME, документы)

**Админ-панель** (`/flvby`)
- Пользователи: бан/разбан, роли, отзыв сессий, удаление
- Инциденты с фильтрами, привязанные IP с картой (OpenStreetMap)

## Архитектура

```mermaid
flowchart LR
    B["Браузер (React SPA)"] --> NG["Nginx unprivileged<br/>SPA + reverse proxy<br/>:80 / :443"]
    NG -->|"/api/*"| BE["FastAPI + Uvicorn<br/>:8000 (внутренний)"]
    BE --> PG[("PostgreSQL 16")]
    BE --> RD[("Redis 7<br/>rate limit")]
    BE -.->|OAuth2| EXT["GitHub / Telegram"]
    BE -.->|уведомления| SMTP["SMTP"]
    BE -.->|Geo-IP| GEO["ipwho.is"]
```

| Компонент | Стек | Роль |
|---|---|---|
| frontend | React 18, Vite 5, TypeScript, FingerprintJS; nginx-unprivileged 1.30 | SPA, reverse proxy, security headers, TLS-терминация |
| backend | Python 3.14, FastAPI, SQLAlchemy 2, Uvicorn | REST API `/api/v1`, сессии, IdP, инциденты |
| postgres | PostgreSQL 16 (alpine) | пользователи, сессии, ключи, устройства, инциденты, IdP |
| redis | Redis 7 (alpine) | счётчики rate limiting |

Все контейнеры — в изолированной сети `authicer_net`; наружу публикуется только
frontend. Схема БД инициализируется из [`db/init.sql`](db/init.sql) при первом
запуске тома. Том `backend_storage` — файлы пользователей, `backend_logs` — журналы.

## Быстрый старт (локально, без TLS)

Требования: Docker с Compose v2.

```bash
git clone https://github.com/evgenyklnn/authicer.git
cd authicer
cp .env.example .env
```

Заполните в `.env` обязательные значения:

| Переменная | Назначение |
|---|---|
| `POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_DB` | параметры БД |
| `DATABASE_URL` | `postgresql+psycopg://user:pass@authicer-postgres:5432/db` |
| `JWT_SECRET_KEY` | секрет подписи JWT, например `openssl rand -hex 32` |
| `REDIS_PASSWORD` / `REDIS_URL` | Redis для rate limiting |
| `SPA_CLIENT_API_KEY` / `SPA_CLIENT_API_KEY_ID` / `SPA_DEVICE_KEY_ID` | ключи собственного SPA (build args фронтенда и seed на старте backend) |

Опционально: `OAUTH_GITHUB_*`, `OAUTH_TELEGRAM_*` (пусто = провайдер выключен),
`SMTP_*` для уведомлений, `SEED_ADMIN_EMAIL` / `SEED_ADMIN_PASSWORD` для
bootstrap-админа. Полный список — [`docs/4_DEPLOY.md`](docs/4_DEPLOY.md).

```bash
docker compose up -d --build   # автоматически подхватывается docker-compose.override.yml
```

- SPA: <http://localhost/> · health API: <http://localhost/api/v1/health>
- Первый админ создаётся при старте backend по `SEED_ADMIN_*` (если админов ещё нет)
- Остановка: `docker compose down` · **Сброс БД**: `docker compose down -v` (удаляет все данные!)

## Production

Production-конфигурация — `docker-compose.yml` + `docker-compose.prod.yml`:

```bash
docker login registry.gitlab.com   # доступ к образам backend/frontend
# сертификаты Let's Encrypt положить в certbot/conf (webroot — certbot/www)
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d
```

- Порты `80/443` → unprivileged nginx `8080/8443`, TLS и HSTS в
  [`nginx/default.prod.conf`](nginx/default.prod.conf)
- В `.env`: `COOKIE_SECURE=true`, `CORS_ENABLED=false` (SPA и API same-origin)
- Prod-overlay также поднимает **self-hosted SonarQube** + отдельный PostgreSQL
  для него (`read_only` + tmpfs) — используется джобой `sonarqube` в CI
- Штатный деплой — автоматически через GitLab CI/CD при пуше в `main` и тегах

## CI/CD (GitLab)

```mermaid
flowchart LR
    T["test<br/>SAST · Secret Detection<br/>SonarQube"] --> B["build<br/>образы backend/frontend<br/>тег = SHA / git tag + latest"]
    B --> S["scan<br/>Container Scanning<br/>(Trivy)"]
    S --> R["release<br/>GitLab Release<br/>(по тегу)"]
    R --> D["deploy:production<br/>SSH → compose pull/up"]
    D -. manual .-> RB["deploy:rollback"]
```

| Стадия | Что делает |
|---|---|
| `test` | GitLab SAST, Secret Detection, Dependency Scanning; SonarQube-сканер с кэшем (MR, `main`, теги) |
| `build` | Docker-сборка обоих образов (dind), push в GitLab Container Registry |
| `scan` | сканирование собранных образов (GitLab Container Scanning / Trivy) |
| `release` | GitLab Release по git-тегу |
| `deploy` | SSH на сервер: `scp` compose-файлов, nginx-конфигов и `db/init.sql`, `docker compose pull && up -d --force-recreate`; environment `production` |
| `rollback` | manual-джоба: повторный деплой версии выбранного пайплайна |

Деплой использует ed25519-ключ из CI-переменной (`SSH_PRIVATE_KEY_BASE64`) и
pinned `known_hosts` (`SSH_HOST_KEY`). Секреты — только в CI/CD variables:
`SONAR_HOST_URL`, `SONAR_TOKEN`, `SSH_*`, `DEPLOY_*`, `CI_DEPLOY_USER/PASSWORD`
(deploy token для registry).

## Безопасность

Подробнее — [`docs/5_SECURITY.md`](docs/5_SECURITY.md). Кратко:

- **Сессии**: refresh-токены в БД только как хэш; cookies `HttpOnly`, `SameSite=Lax`,
  `Secure` в production; отзыв сессий при logout/бане
- **Ключи и устройства**: Ed25519, секрет один раз; fingerprint хранится как хэш;
  challenge с TTL и защитой от повторного использования
- **IdP**: одноразовые коды (`sha256` в БД), exact-match `redirect_uri`, ротация
  `client_secret`, изоляция отпечатка от сторонних приложений
- **Rate limiting** (Redis): например, login — 5/60 с, register — 10/60 с; `429 RATE_LIMIT_EXCEEDED`
- **HTTP-заголовки** (nginx): HSTS, CSP (`Report-Only` → enforce по
  [процедуре](nginx/README.md)), `X-Frame-Options`, COOP, `nosniff`,
  `Referrer-Policy`, `Permissions-Policy`
- **Контейнеры**: multi-stage сборки, backend под non-root (`appuser`),
  unprivileged nginx, `cap_drop: ALL` у frontend, healthchecks, БД без
  опубликованных портов, конфиги смонтированы read-only
- **Трассировка**: каждый ответ — `X-Request-Id`; ошибки в едином формате
  `{ error: { code, message, requestId } }` ([коды](backend/docs/api-errors.md))
- **CI**: SAST, Secret Detection, Dependency и Container Scanning, SonarQube

## Структура репозитория

```
├── backend/            # FastAPI: api/, core/, models/, schemas/, services/, middleware/
│   ├── Dockerfile      # multi-stage, python:3.14-alpine, non-root
│   └── docs/           # API reference, коды ошибок
├── frontend/           # React SPA (src/modules: auth, account, user, home)
│   └── Dockerfile      # node:20 build → nginx-unprivileged:1.30
├── nginx/              # default.dev.conf / default.prod.conf / csp-policy.conf
├── db/init.sql         # начальная схема PostgreSQL
├── docs/               # SRS, спецификации, деплой, безопасность, swagger.yaml
├── docker-compose.yml            # базовый стек: postgres, redis, backend, frontend
├── docker-compose.override.yml   # dev: локальная сборка, :80, без TLS
├── docker-compose.prod.yml       # prod: TLS-порты, certbot, SonarQube
└── .gitlab-ci.yml                # test → build → scan → release → deploy
```

## Документация

| Документ | Содержание |
|---|---|
| [`docs/1_SRS.md`](docs/1_SRS.md) | функциональные и нефункциональные требования |
| [`docs/2_SYSTEM_SPECS.md`](docs/2_SYSTEM_SPECS.md) | структура ПО, компоненты |
| [`docs/3_USER_SPECS.md`](docs/3_USER_SPECS.md) | руководство пользователя и администратора |
| [`docs/4_DEPLOY.md`](docs/4_DEPLOY.md) | развёртывание, переменные окружения |
| [`docs/5_SECURITY.md`](docs/5_SECURITY.md) | модель безопасности |
| [`docs/api/swagger.yaml`](docs/api/swagger.yaml) | OpenAPI-контракт (открыть в Swagger Editor) |
| [`backend/docs/api-reference.md`](backend/docs/api-reference.md) | интеграция внешних приложений (fingerprint, public API) |
| [`nginx/README.md`](nginx/README.md) | конфигурация nginx и CSP-rollout |
