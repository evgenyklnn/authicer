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

    authicer["Authicer<br/>аутентификация и сессии"]

    oauth["OAuth<br/>GitHub"]
    smtp["SMTP"] 
    iplookup["ipwho.is"]

    user -->|HTTPS| authicer
    admin -->|HTTPS| authicer
    client -->|HTTPS API| authicer

    authicer -->|OAuth2| oauth
    authicer -->|SMTP| smtp
    authicer -->|HTTP| iplookup
```

### Уровень контейнеров

```mermaid
flowchart TB
    user(["Пользователь"])

    subgraph authicer["Authicer (Docker Compose)"]
        spa["Web UI<br/>React / Vite"]
        nginx["Nginx<br/>статика, proxy /api"]
        api["Backend API<br/>FastAPI /api/v1"]
        pg[("PostgreSQL 16")]
        redis[("Redis 7")]
    end

    user -->|":80 HTTPS"| spa
    spa --> nginx
    nginx -->|proxy| api
    api --> pg
    api --> redis
```

## Схема базы данных (ERD)

```mermaid
erDiagram
    users ||--o{ user_sessions : "1:N"
    users ||--o| user_ip_addresses : "1:0..1"
    users ||--o{ api_keys : "1:N"
    users ||--o{ devices : "1:N"
    users ||--o{ incidents : "1:N"

    api_keys ||--o{ devices : "1:N"
    devices ||--o{ challenges : "1:N"
    devices ||--o{ user_sessions : "0..1:N"

    users {
        uuid id PK
        string email UK
        string password_hash
        enum role
        boolean two_factor_enabled
        timestamptz ban_until
    }
    user_ip_addresses {
        uuid id PK
        uuid user_id FK_UK
        string ip
        string country
        float latitude
        float longitude
    }
    api_keys {
        uuid id PK
        uuid user_id FK
        bytes public_key
        string name
        timestamptz revoked_at
    }
    devices {
        uuid id PK
        uuid user_id FK
        uuid api_key_id FK
        bytes fingerprint_hash
        enum status
        timestamptz last_used
    }
    challenges {
        uuid id PK
        uuid device_id FK
        bytes challenge
        timestamptz expires_at
        boolean used
    }
    user_sessions {
        uuid id PK
        uuid user_id FK
        uuid device_id FK_nullable
        bytes refresh_token_hash
        timestamptz expires_at
        timestamptz revoked_at
    }
    incidents {
        uuid id PK
        uuid user_id FK
        string incident_type
        int weight
        enum notification_type
        jsonb details
    }
```

## Потоки данных


### Регистрация


```mermaid
flowchart TD
    C[Клиент] --> R[POST /auth/register]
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
    L[POST /auth/login] --> A[auth_service]
    A --> U[(users)]
    A -->|2FA выкл| S[session + cookies]
    A -->|2FA вкл| T[JWT в ответе]
    T --> V[POST /auth/totp-verify]
    V --> S
    S --> US[(user_sessions)]
```

### OAuth

```mermaid
flowchart LR
    B[браузер] -->|authorize| P[Google / GitHub]
    P --> CB[/auth/oauth/callback]
    CB --> U[(users)]
    CB --> S[session + cookies]
    S --> B
```

### Сессия: refresh и logout

```mermaid
flowchart LR
    REF[POST /auth/refresh] --> US[(user_sessions)]
    REF --> C[cookie access]
    OUT[POST /auth/logout] --> US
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
    K[POST /me/api-keys] --> AK[(api_keys)]
    K --> CL[secret_key клиенту]
    CL --> FP[fingerprint /public]
```

### Бан администратором

```mermaid
flowchart LR
    B[POST /admin/.../ban] --> U[(users)]
    B --> US[(отзыв сессий)]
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
