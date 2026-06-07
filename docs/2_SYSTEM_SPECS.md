# Описание системы

## Структура ПО

Перечень программных компонентов (разрабатываемых и используемых) с указанием роли в системе.

**Nginx** 1.30 (nginxinc/nginx-unprivileged). Reverse proxy и веб-сервер: раздача SPA, проксирование запросов `/api/*` на backend, security headers.

**Frontend (SPA)** — React 18, Vite, TypeScript. Пользовательский интерфейс: регистрация, вход, OAuth, 2FA (TOTP), профиль, API-ключи, устройства, OAuth-приложения, админ-панель.

**Backend API** — Python 3, FastAPI, SQLAlchemy, Uvicorn. REST API `/api/v1`: аутентификация, JWT-сессии, fingerprint-устройства, OAuth-вход, OAuth IDP для сторонних приложений, администрирование.

**PostgreSQL** 16. СУБД основного хранилища: пользователи, сессии, ключи, устройства, инциденты, сущности OAuth IDP.

**Redis** 7. Кэш счётчиков rate limiting.

**OAuth-провайдеры** (GitHub, Telegram). Внешняя авторизация пользователей через OAuth2.

**SMTP-сервер**. Отправка почтовых уведомлений.

**Гео-IP сервис** (ipwho.is). Определение страны и координат по IP-адресу при регистрации и входе.

## Структурная схема ПО в нотации C4

[Схемы для БИП.drawio](https://drive.google.com/file/d/1RGQRqVJRFgVp-c5ZkZF-2g1yb2Wvgqfu/view?usp=sharing)
