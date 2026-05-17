# Описание системы

## Структура ПО

| № | Компонент | Технология | Роль в системе |
|---|-----------|------------|----------------|
| 1 | **Nginx** (в контейнере frontend) | nginx:alpine | Reverse proxy `/api/*` → backend; раздача SPA; security headers; gzip |
| 2 | **Frontend** | React 18, Vite, TypeScript | UI: регистрация, вход, OAuth, TOTP, профиль, ключи, устройства, админ-панель |
| 3 | **Backend** | Python 3, FastAPI, SQLAlchemy, Pydantic | REST API `/api/v1`, бизнес-логика, JWT, сессии, fingerprint, admin |
| 4 | **PostgreSQL** | 16-alpine | Пользователи, сессии, ключи, устройства, challenges, инциденты |
| 5 | **Redis** | 7-alpine | Rate limiting |
| 6 | **SMTP** | внешний | Почтовые уведомления при настроенных `SMTP_*` |

Исходники: `frontend/`, `backend/`, схема БД `db/init.sql`, оркестрация `docker-compose.yml`.

## Структурная схема (C4, упрощённый Mermaid)

### Уровень контекста

```mermaid
flowchart TB
    user(["Пользователь"])
    admin(["Администратор"])
    client(["Клиентское приложение"])
    authicer["Authicer"]
    oauth["OAuth GitHub"]
    smtp["SMTP"]
    iplookup["ipwho.is"]

    user -->|HTTPS| authicer
    admin -->|HTTPS| authicer
    client -->|HTTPS| authicer
    authicer -->|OAuth2| oauth
    authicer -->|SMTP| smtp
    authicer -->|HTTP| iplookup
```

### Уровень контейнеров

Блоки ниже — контейнеры Docker Compose (без `subgraph`, чтобы в GitLab не было серого фона).

```mermaid
flowchart TB
    user(["Пользователь"])
    spa["Web UI React"]
    nginx["Nginx"]
    api["Backend FastAPI"]
    pg[("PostgreSQL")]
    redis[("Redis")]

    user -->|HTTPS| spa
    spa --> nginx
    nginx -->|proxy api| api
    api --> pg
    api --> redis
```

## Схема базы данных (ERD)

```mermaid
erDiagram
    users ||--o{ user_sessions : has
    users ||--o| user_ip_addresses : has
    users ||--o{ api_keys : owns
    users ||--o{ devices : owns
    users ||--o{ incidents : has
    api_keys ||--o{ devices : binds
    devices ||--o{ challenges : has
    devices ||--o{ user_sessions : optional
```

Поля таблиц — в `db/init.sql`.

## Потоки данных


### Регистрация


```mermaid
flowchart TD
    C[Клиент] --> R["POST auth register"]
    R --> S[register_user]
    S --> U[(users)]
    S --> IP[save_user_ip]
    IP --> IPL[(user_ip_addresses)]
    S --> N[notify ADMIN]
    N --> I[(incidents)]
```

### Вход по паролю и TOTP

```mermaid
flowchart TD
    L["POST auth login"] --> A[auth_service]
    A --> U[(users)]
    A -->|2FA выкл| S[session + cookies]
    A -->|2FA вкл| T[JWT в ответе]
    T --> V["POST auth totp-verify"]
    V --> S
    S --> US[(user_sessions)]
```

### OAuth

```mermaid
flowchart LR
    B[браузер] -->|authorize| P[OAuth провайдер]
    P --> CB[oauth callback]
    CB --> U[(users)]
    CB --> S[session и cookies]
    S --> B
```

### Сессия: refresh и logout

```mermaid
flowchart LR
    REF["POST auth refresh"] --> US[(user_sessions)]
    REF --> C[cookie access]
    OUT["POST auth logout"] --> US
    OUT --> X[очистка cookies]
```


### Fingerprint

```mermaid
flowchart TD
    REG[device-register] --> D[(devices)]
    REG --> CH[(challenges)]
    C1[device-challenge] --> FS[check_device_status]
    FS --> D
    FS -->|200| S[session + cookies]
    FS -->|202| CH
    CH --> C2[device-verify]
    C2 --> S
```


### API keys

```mermaid
flowchart LR
    K["POST me api-keys"] --> AK[(api_keys)]
    K --> CL[secret_key клиенту]
    CL --> FP[public fingerprint API]
```

### Бан администратором

```mermaid
flowchart LR
    B["POST admin ban"] --> U[(users)]
    B --> US[user_sessions]
    B --> I[(incidents)]
    B --> M[email]
```

### Rate limit

```mermaid
flowchart TD
    R[HTTP request] --> RL[check_rate_limit]
    RL --> Redis[(Redis INCR)]
    Redis -->|OK| H[handler]
    Redis -->|лимит| E[429]
```
