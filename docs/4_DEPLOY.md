# Руководство по настройке и запуску системы

## Локальное тестирование

При локальном тестировании используются `docker-compose.yml` и `docker-compose.override.yml`, `nginx/default.dev.conf` (без TLS). 

1. Клонировать репозиторий и перейти в корень проекта.

2. Создать `.env` из примера:

   ```
   copy .env.example .env
   ```

3. Задать обязательные значения (см. таблицу ниже): как минимум `POSTGRES_*`, `DATABASE_URL`, `JWT_SECRET_KEY`, `REDIS_PASSWORD`, `REDIS_URL`.

4. Запуск:
   ```
   docker compose up -d --build
   ```

5. Остановка:
   ```
   docker compose down
   ```

## Production-конфигурация

Деплой на authicer.waslab.top выполняется при помощи GitLab CI/CD при коммитах в main и создании тэгов. В `.gitlab-ci.yml` имеются команды для деплоя. Для ручного развертывания необходимо скопировать как минимум `docker-compose.yml`, `docker-compose.prod.yml`, директории `nginx` и `sql`.

Для получения образов `authicer/frontend` и `authicer/backend` из container registry необходимо войти в `registry.gitlab.com` при помощи `docker login`.

Также необходимо получить сертификаты при помощи certbot и поместить их в `certbot/conf`

Настройка `.env` аналогична локальной.

Все команды docker-compose должны выполняться с указанием двух файлов (`docker compose -f docker-compose.yml -f docker-compose.prod.yml`). Например, запуск:
```
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d
```

### Сброс базы данных

```
docker compose down -v
docker compose up -d --build
```

> Внимание: `-v` удаляет все данные PostgreSQL.

## Структура compose-сервисов

| Сервис | Контейнер | Порты (host) |
|--------|-----------|--------------|
| postgres | authicer-postgres | внутренняя сеть |
| redis | authicer-redis | внутренняя сеть |
| backend | authicer-backend | внутренняя сеть |
| frontend | authicer-frontend | `80:8080`, `443:8443` |

Сеть: `authicer_net`. Тома: `authicer_pgdata`, `backend_storage`, `backend_logs`.

## Переменные окружения

| Имя переменной | Описание | Пример / по умолчанию |
|----------------|----------|------------------------|
| `POSTGRES_USER` | Пользователь PostgreSQL | `authicer` |
| `POSTGRES_PASSWORD` | Пароль PostgreSQL | задать в `.env` |
| `POSTGRES_DB` | Имя БД | `authicer` |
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

## Траблшутинг

| Симптом | Действие |
|---------|----------|
| `401` / ошибка БД | Проверить `DATABASE_URL`, логи `docker logs authicer-backend` |
| `429 RATE_LIMIT_EXCEEDED` | Redis недоступен или лимит исчерпан; проверить `REDIS_URL` |
| Просмотр API | Импортировать `docs/api/swagger.yaml` в Swagger Editor |
| OAuth redirect mismatch | `OAUTH_CALLBACK_URL` должен совпадать с настройками приложения у провайдера |
