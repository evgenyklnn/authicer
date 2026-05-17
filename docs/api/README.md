# Описание внешнего HTTP API

Актуальная спецификация — файл [`swagger.yaml`](swagger.yaml) (OpenAPI 3.0, префикс `/api/v1`). Дополнительно: [`backend/docs/api-reference.md`](../../backend/docs/api-reference.md) и таблица кодов ошибок [`backend/docs/api-errors.md`](../../backend/docs/api-errors.md).

## Как открыть Swagger UI

С backend спецификация не раздаётся. Удобнее всего импортировать `swagger.yaml` в [Swagger Editor](https://editor.swagger.io/) (File → Import file). В Cursor/VS Code можно поставить расширение для preview OpenAPI. Локально через Docker:

```powershell
cd D:\study_proc\bips\authicer
docker run --rm -p 8081:8080 -e SWAGGER_JSON=/spec/swagger.yaml -v "${PWD}/docs/api:/spec" swaggerapi/swagger-ui
```

Далее в браузере: http://localhost:8081

Для «Try it out» должен быть поднят стенд; в spec указаны `http://localhost/api/v1` (через nginx) и `http://127.0.0.1:8000/api/v1` (uvicorn).

## Обновление после правок API

```powershell
$env:DATABASE_URL = "postgresql+psycopg://u:p@localhost/db"
$env:JWT_SECRET_KEY = "build-only"
py -3 -m pip install pyyaml
py -3 backend/scripts/build_openapi_spec.py
```

## Ошибки и аутентификация

Тело ошибки: `error.code`, `error.message`, `requestId`; тот же id — в заголовке `X-Request-Id`. Пример:

```json
{
  "error": {
    "code": "INVALID_CREDENTIALS",
    "message": "Invalid email or password.",
    "requestId": "550e8400-e29b-41d4-a716-446655440000"
  }
}
```

Браузерные сценарии — cookies `authicer_access` / `authicer_refresh`; программный клиент — `Authorization: Bearer`. Интеграции на `/public/*` — заголовок `X-Api-Key-Secret` (и при желании `X-Api-Key-Id`).
