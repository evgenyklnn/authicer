
## Обновление после правок API

```powershell
$env:DATABASE_URL = "postgresql+psycopg://u:p@localhost/db"
$env:JWT_SECRET_KEY = "build-only"
py -3 -m pip install pyyaml
py -3 backend/scripts/build_openapi_spec.py
```