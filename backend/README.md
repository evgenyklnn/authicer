## 1. DB usage

1. В **корне репозитория** создайте `.env` :

   ```bash
   copy .env.example .env
   ```

2. Запуск из **корня репозитория**:

   ```bash
   docker compose up -d
   ```

3. Дождаться `healthy`.


## 2. Python venv

```bash
cd backend
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
```

Дальше команды Alembic выполняйте из каталога **`backend`** (чтобы находились `alembic.ini` и пакет `app`).

## 3. Alembic usage

### Текущая версия БД

```bash
.\.venv\Scripts\alembic current
```

### Применить все миграции (создать таблицы)

```bash
.\.venv\Scripts\alembic upgrade head
```

### Откатить последнюю миграцию

```bash
.\.venv\Scripts\alembic downgrade -1
```

### История ревизий

```bash
.\.venv\Scripts\alembic history
```

### Новая миграция после изменения моделей

1. Правите SQLAlchemy-модели в `app/models/`.
2. Сгенерировать черновик (сравнение с БД):

   ```bash
   .\.venv\Scripts\alembic revision --autogenerate -m "краткое описание"
   ```

3. **Обязательно открыть** созданный файл в `alembic/versions/`, проверить SQL.

Применить:
   ```bash
   .\.venv\Scripts\alembic upgrade head
   ```


### Офлайн-SQL

```bash
.\.venv\Scripts\alembic upgrade head --sql
```

## 4. HTTP API

Убедитесь, что в корневом `.env` заданы **`DATABASE_URL`**, **`JWT_SECRET_KEY`**, при необходимости **`BCRYPT_ROUNDS`** и **`JWT_EXPIRE_MINUTES`** (см. `.env.example`).

Запуск из каталога **`backend`**:

```bash
.\.venv\Scripts\uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

- Префикс: **`/api/v1`**
- Проверка: `GET /api/v1/health`
- Регистрация: `POST /api/v1/auth/register` — тело `{"email":"...","password":"..."}`  
  Пароль: минимум 8 символов, минимум одна буква и одна цифра. Хэш: **bcrypt** (пакет `bcrypt`), число раундов (cost) — **`BCRYPT_ROUNDS`** в `.env` (по умолчанию 12), см. `app/core/config.py` и `app/core/security.py`.
- Вход: `POST /api/v1/auth/login` — при неверных данных **одинаковый** ответ `401` / `INVALID_CREDENTIALS` (защита от перечисления пользователей).

Формат ошибок и таблица кодов HTTP: **`docs/api-errors.md`**.