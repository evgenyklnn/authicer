# Руководство по настройке и запуску системы

Все компоненты системы запускаются в Docker-контейнерах при помощи Docker Compose. Для этого были разработаны образы контейнеров для фронтенда и бэкенда, а также использованы образы PostgreSQL и Redis из Docker Hub. Доступно два варианта запуска: локальный для разработки и тестирования (без TLS) и production. Для них реализованы различные конфигурации Docker Compose и Nginx.

## Образы frontend и backend

Для образов frontend и backend были написаны Dockerfile, размещенные в директориях /frontend и /backend репозитория соответственно. Данные образы используют многоэтапную сборку, что позволяет уменьшить их размер

Образ backend включает FastAPI-приложение, веб-сервером для которого выступает Uvicorn.

Образ frontend включает веб-сервер Nginx, выполняющий роль реверс-прокси и SPA-сервера. React-приложение собирается в процессе сборки образа, его файлы раздаются Nginx.

В CI/CD на этапе `build` реализована сборка образов authicer/frontend и authicer/backend и их размещение в реестре контейнеров репозитория GitLab, откуда они могут быть получены для запуска системы.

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

## 3.4 Описание конфигурации Docker Compose
Запускаемая система включает 4 контейнера:
- frontend (образ - authicer/frontend) - Nginx, выполняющий роль реверс-прокси и SPA-сервера;
- backend (образ - authicer/backend) - API-сервис;
- postgres - база данных PostgreSQL;
- redis - база данных Redis.

Все контейнеры объединены в Docker-сеть authicer_net, порты пробрасываются только для frontend (80 в локальном варианте, 80 и 443 в production).

Используются следующие Docker-тома:
- authicer_pgdata - том с данными PostgreSQL;
- backend_storage - том для хранения загружаемых пользователями файлов;
- backend_logs - том с журналами бэкенда.

## Переменные окружения

| Имя переменной | Описание | Пример / по умолчанию |
|----------------|----------|------------------------|
| `POSTGRES_USER` | Пользователь PostgreSQL | `authicer` |
| `POSTGRES_PASSWORD` | Пароль PostgreSQL | задать в `.env` |
| `POSTGRES_DB` | Имя БД | `authicer` |
| `DATABASE_URL` | URL для подключения backend к БД | `postgresql+psycopg://user:pass@authicer-postgres:5432/database` |
| `JWT_SECRET_KEY` | Секрет подписи JWT | длинная случайная строка |
| `JWT_EXPIRE_MINUTES` | Время жизни access JWT | `60` |
| `BCRYPT_ROUNDS` | Количество итераций в bcrypt | `12` |
| `OAUTH_CALLBACK_URL` | Redirect URI OAuth | `https://authicer.waslab.top/api/v1/auth/oauth/callback` |
| `OAUTH_SUCCESS_REDIRECT_URL` | Куда редиректить после OAuth | `https://authicer.waslab.top/oauth/success` |
| `OAUTH_GITHUB_CLIENT_ID` | GitHub OAuth | пусто = провайдер выключен |
| `OAUTH_GOOGLE_CLIENT_ID` | Google OAuth | пусто = провайдер выключен |
| `AVATAR_DIR` | Каталог аватаров | `backend/storage/avatars` |
| `AVATAR_MAX_BYTES` | Лимит размера аватара | `2000000` |
| `SMTP_HOST`, `SMTP_PORT` | SMTP-сервер | по провайдеру |
| `EMAIL`, `EMAIL_PASSWORD` | Учётка SMTP | — |
| `REDIS_PASSWORD` | Пароль Redis | задать в `.env` |
| `REDIS_URL` | URL Redis для rate limit | `redis://:pass@authicer-redis:6379/0` |
| `RATE_LIMIT_ENABLED` | Включить rate limiting | `true` |
| `SEED_ADMIN_EMAIL` | Email bootstrap-админа | опционально |
| `SEED_ADMIN_PASSWORD` | Пароль bootstrap-админа | опционально |
