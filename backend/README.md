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