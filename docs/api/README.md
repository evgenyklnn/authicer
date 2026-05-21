## Документы

- [`idp-quickstart.md`](./idp-quickstart.md) — **единое** подключение App B (Node/Django + кнопки).
- [`idp-integration-contract.md`](./idp-integration-contract.md) — стандартные URL `/auth/authicer/*`.
- [`oauth-idp.md`](./oauth-idp.md) — протокол Authicer IDP, HTTP API, `authicer-button.js` (consent).
- [`../../packages/authicer-idp-node/README.md`](../../packages/authicer-idp-node/README.md) — Node SDK.
- [`swagger.yaml`](./swagger.yaml) — OpenAPI спецификация всех публичных эндпоинтов.

## Обновление после правок API

```powershell
$env:DATABASE_URL = "postgresql+psycopg://u:p@localhost/db"
$env:JWT_SECRET_KEY = "build-only"
py -3 -m pip install pyyaml
py -3 backend/scripts/build_openapi_spec.py
```