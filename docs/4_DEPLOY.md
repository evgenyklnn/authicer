# Руководство по настройке и запуску системы

> Установка и запуск **Authicer** в среде разработки и через Docker Compose.

## Требования

| Компонент | Версия (рекомендуется) |
|-----------|-------------------------|
| Docker + Docker Compose | актуальные stable |
| Python (локальный backend) | 3.11+ |
| Node.js (локальный frontend) | 18+ |

## Быстрый старт (Docker)

1. Клонировать репозиторий и перейти в корень проекта.

2. Создать `.env` из примера:

   ```powershell
   copy .env.example .env
   ```

3. Задать обязательные значения (см. таблицу ниже): как минимум `POSTGRES_*`, `DATABASE_URL`, `JWT_SECRET_KEY`, `REDIS_PASSWORD`, `REDIS_URL`.

4. Запуск:

   ```powershell
   docker compose up -d --build
   ```

5. Проверка (продакшен-стенд):

   | Проверка | URL / команда |
   |----------|----------------|
   | Сайт | [https://authicer.waslab.top/](https://authicer.waslab.top/) |
   | Frontend health | `https://authicer.waslab.top/health` → `healthy` |
   | API health | `https://authicer.waslab.top/api/v1/health` → `{"status":"ok"}` |
   | OpenAPI | `docs/api/swagger.yaml` (см. `docs/api/README.md`) |

   На той же машине, где крутится Docker без внешнего DNS: `http://localhost/health`, `http://localhost/api/v1/health`.

6. Схема БД создаётся автоматически из `db/init.sql` при **первом** запуске пустого тома `authicer_pgdata`.

### Сброс базы (если схема устарела)

```powershell
docker compose down -v
docker compose up -d --build
```

> Внимание: `-v` удаляет все данные PostgreSQL.

## Локальный запуск backend (без Docker API)

1. PostgreSQL и Redis должны быть доступны (можно только `postgres` + `redis` из compose).

2. В `.env` для хоста Windows/macOS заменить хосты в URL:
   - `DATABASE_URL=postgresql+psycopg://user:password@localhost:5432/database` — если Postgres не проброшен, добавьте `ports` в compose или используйте контейнер с пробросом.
   - `REDIS_URL=redis://:password@localhost:6379/0`

3. Из каталога `backend`:

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\pip install -r requirements.txt
   .\.venv\Scripts\uvicorn app.main:app --reload --host 127.0.0.1 --port 8000 --proxy-headers
   ```

Подробнее: `backend/README.md`.

## Локальный запуск frontend

```powershell
cd frontend
npm install
npm run dev
```

Vite dev-server проксирует API согласно `vite.config.ts`.

## Структура compose-сервисов

| Сервис | Контейнер | Порты (host) |
|--------|-----------|--------------|
| postgres | authicer-postgres | внутренняя сеть |
| redis | authicer-redis | внутренняя сеть |
| backend | authicer-backend | `8000:8000` |
| frontend | authicer-frontend | `80:8080` |

Сеть: `authicer_net`. Тома: `authicer_pgdata`, `backend_storage`, `backend_logs`.

## Переменные окружения

| Имя переменной | Описание | Пример / по умолчанию |
|----------------|----------|------------------------|
| `POSTGRES_USER` | Пользователь PostgreSQL | `user` |
| `POSTGRES_PASSWORD` | Пароль PostgreSQL | задать в `.env` |
| `POSTGRES_DB` | Имя БД | `database` |
| `DATABASE_URL` | SQLAlchemy URL для backend | `postgresql+psycopg://user:pass@authicer-postgres:5432/database` (в Docker) |
| `JWT_SECRET_KEY` | Секрет подписи JWT | длинная случайная строка |
| `JWT_EXPIRE_MINUTES` | Время жизни access JWT | `60` |
| `BCRYPT_ROUNDS` | Cost bcrypt | `12` |
| `OAUTH_CALLBACK_URL` | Redirect URI OAuth | `https://authicer.waslab.top/api/v1/auth/oauth/callback` |
| `OAUTH_SUCCESS_REDIRECT_URL` | Куда редиректить после OAuth | `https://authicer.waslab.top/oauth/success` |
| `OAUTH_GITHUB_CLIENT_ID` / `SECRET` | GitHub OAuth | пусто = провайдер выключен |
| `OAUTH_GOOGLE_CLIENT_ID` / `SECRET` | Google OAuth | пусто = провайдер выключен |
| `AVATAR_DIR` | Каталог аватаров | `backend/storage/avatars` |
| `AVATAR_MAX_BYTES` | Лимит размера аватара | `2000000` |
| `SMTP_HOST`, `SMTP_PORT` | SMTP-сервер | по провайдеру |
| `EMAIL`, `EMAIL_PASSWORD` | Учётка SMTP | — |
| `REDIS_PASSWORD` | Пароль Redis | задать в `.env` |
| `REDIS_URL` | URL Redis для rate limit | `redis://:pass@authicer-redis:6379/0` |
| `RATE_LIMIT_ENABLED` | Включить rate limiting | `true` |
| `SEED_ADMIN_EMAIL` | Email bootstrap-админа | опционально |
| `SEED_ADMIN_PASSWORD` | Пароль bootstrap-админа | опционально |

### Важно про пароль PostgreSQL

Пароль в `.env` применяется к **новому** тома при первом `docker compose up`. Если том `authicer_pgdata` уже создан со старым паролем, смена `.env` не изменит пароль внутри БД — нужен `docker compose down -v` или `ALTER USER` вручную.

### DATABASE_URL: Docker vs локальный uvicorn

| Среда | Хост в URL |
|-------|------------|
| Backend в Docker | `authicer-postgres` |
| uvicorn на хосте | `localhost` (и проброс порта 5432, если нужен) |

## CI/CD

Сборка образов и деплой описаны в `.gitlab-ci.yml` (registry `registry.gitlab.com/zakalu/authicer/...`).

## Диагностика

| Симптом | Действие |
|---------|----------|
| `401` / ошибка БД | Проверить `DATABASE_URL`, логи `docker logs authicer-backend` |
| `429 RATE_LIMIT_EXCEEDED` | Redis недоступен или лимит исчерпан; проверить `REDIS_URL` |
| Просмотр API | Импортировать `docs/api/swagger.yaml` в Swagger Editor |
| OAuth redirect mismatch | `OAUTH_CALLBACK_URL` должен совпадать с настройками приложения у провайдера |
