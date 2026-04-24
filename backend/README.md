## 1. DB usage

1. В **корне репозитория** создайте `.env` :

   ```bash
   copy .env.example .env
   ```

2. Запуск из **корня репозитория**:

   ```bash
   docker compose up -d
   ```

3. Дождаться `healthy`. Схема создаётся автоматически из **`db/init.sql`** при первом запуске пустого тома PostgreSQL.

Если база уже существовала без новых таблиц/колонок:

```bash
docker compose down -v
docker compose up -d
```

Без Docker: примените скрипт вручную к пустой БД, например:

```bash
psql -h localhost -U authicer -d authicer -f db/init.sql
```

## 2. Python venv

```bash
cd backend
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
```

Изменения схемы вносить в **`db/init.sql`**

## 3. HTTP API

Убедитесь, что в корневом `.env` заданы **`DATABASE_URL`**, **`JWT_SECRET_KEY`**, при необходимости **`BCRYPT_ROUNDS`** и **`JWT_EXPIRE_MINUTES`** (см. `.env.example`).

Запуск из каталога **`backend`**:

```bash
.\.venv\Scripts\uvicorn app.main:app --reload --host 127.0.0.1 --port 8000 --proxy-headers
```

- Префикс: **`/api/v1`**
- Проверка: `GET /api/v1/health`
- Регистрация: `POST /api/v1/auth/register` — тело `{"email":"...","password":"..."}`  
  Пароль: минимум 8 символов, минимум одна буква и одна цифра. Хэш: **bcrypt** (пакет `bcrypt`), число раундов (cost) — **`BCRYPT_ROUNDS`** в `.env` (по умолчанию 12), см. `app/core/config.py` и `app/core/security.py`.
- Вход: `POST /api/v1/auth/login` — при неверных данных **одинаковый** ответ `401` / `INVALID_CREDENTIALS` (защита от перечисления пользователей).
- Загрузки файлов: обработку ошибок `413` и `415` сейчас выполняет **приложение** (единый JSON-формат с `code/message/requestId`).  
  Для аватара действует whitelist MIME: `image/jpeg`, `image/png`, `image/webp`; при превышении лимита возвращается явное сообщение "file is too large".

Формат ошибок и таблица кодов HTTP: **`docs/api-errors.md`**.