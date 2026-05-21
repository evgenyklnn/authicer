# authicer-idp

Единая библиотека Node.js для App B: стандартные маршруты `/auth/authicer/*`, `createExpressRouter()`, embed-кнопки.

| Документ | Содержание |
|----------|------------|
| [idp-quickstart.md](../../docs/api/idp-quickstart.md) | Подключение за 5 минут (`authicer-button.js` + Node callback) |
| [idp-integration-contract.md](../../docs/api/idp-integration-contract.md) | Единый контракт URL |
| [oauth-idp.md](../../docs/api/oauth-idp.md) | HTTP API Authicer |

**UI:** `static/authicer-idp-embed.js` — атрибуты `data-authicer-device-login` и `data-authicer-register`.

Пример: [examples/rocketchat/companion](../../examples/rocketchat/companion/).

---

## Назначение

Библиотека решает задачи **сервера App B**:

1. Собрать URL страницы согласия Authicer и отправить пользователя редиректом (браузер).
2. Сохранить и проверить `state` (защита от CSRF).
3. Обменять одноразовый `code` на результат **только server-to-server** (`client_secret` не покидает бэкенд).

Сбор отпечатка (FingerprintJS) выполняется **на домене Authicer**, не в App B. Сырой fingerprint в App B не передаётся.

---

## Что идёт через браузер, а что — только сервер

| Данные | Где | Комментарий |
|--------|-----|-------------|
| `client_id`, `login`, `intent`, `redirect_uri`, `state` | Редирект в браузере | Публичные параметры OAuth-ссылки |
| Отпечаток устройства | Только Authicer | Consent на `/idp/consent` |
| `code`, `state` в query callback | Браузер → App B | Одноразовый код, как в OAuth |
| `client_secret` + обмен `code` | **Только бэкенд App B** | `exchangeCode()` → `POST /api/v1/idp/exchange` |

**Никогда** не передавайте `client_secret` во фронтенд, мобильное приложение или публичный JS.

---

## Модель безопасности

| Intent | Когда можно запускать | Где в UI App B |
|--------|----------------------|----------------|
| `register` | Только если пользователь **уже вошёл** в App B | Настройки / безопасность аккаунта |
| `verify` | Со страницы **логина** (сессии ещё нет) | Кнопка «Войти по устройству» |

**Запрещено:** кнопка `register` на публичной странице входа — злоумышленник мог бы привязать своё устройство к чужому email.

Маршрут `GET /auth/authicer/register` в Express-роутере библиотеки защищён хуком `isAuthenticated`.

---

## Предварительные требования

1. В Authicer зарегистрировано OAuth-приложение (**Настройки → OAuth applications**).
2. Скопированы `client_id` и **одноразовый** `client_secret` (потом не восстанавливается).
3. В списке redirect URI указан **точный** URL callback App B, например:
   `https://app-b.example.com/auth/authicer/callback`
4. Node.js **≥ 18** (нужен встроенный `fetch`).
5. Для готового роутера — **Express ≥ 4.18** в приложении-хосте (peer dependency).

---

## Установка

Из монорепозитория:

```bash
npm install file:../../packages/authicer-idp-node
```

В `package.json` App B:

```json
{
  "dependencies": {
    "authicer-idp": "file:../../../packages/authicer-idp-node",
    "express": "^4.21.0"
  }
}
```

Публикация в npm может отличаться; в разработке используется path-зависимость.

---

## Переменные окружения

| Переменная | Описание |
|------------|----------|
| `AUTHICER_BASE_URL` | Публичный origin Authicer, без завершающего `/` (например `https://authicer.example.com` или `http://127.0.0.1`) |
| `AUTHICER_CLIENT_ID` | `app_…` из настроек OAuth |
| `AUTHICER_CLIENT_SECRET` | Секрет, показанный один раз при создании приложения |
| `AUTHICER_REDIRECT_URI` | Тот же URL, что в redirect URIs OAuth-приложения |

Пример: [examples/rocketchat/companion/.env.example](../../examples/rocketchat/companion/.env.example).

---

## Быстрый старт (Express)

```js
require('dotenv').config();

const express = require('express');
const session = require('express-session');
const { AuthicerIdp, AuthicerIdpError } = require('authicer-idp');

const idp = new AuthicerIdp({
  baseUrl: process.env.AUTHICER_BASE_URL,
  clientId: process.env.AUTHICER_CLIENT_ID,
  clientSecret: process.env.AUTHICER_CLIENT_SECRET,
  redirectUri: process.env.AUTHICER_REDIRECT_URI,
});

const app = express();
app.use(session({ secret: process.env.SESSION_SECRET, resave: false, saveUninitialized: false }));

function isAuthenticated(req) {
  return Boolean(req.session?.user?.email);
}

app.use(
  '/auth/authicer',
  idp.createExpressRouter({
    express, // обязательно: require('express') из вашего приложения
    isAuthenticated,
    onUnauthenticated: (req, res) => res.redirect('/login'),
    getLogin: (req) => req.session.user.email,
    getVerifyLogin: (req) => String(req.query.login || '').trim(),
    saveState: (req, res, { state }) => {
      req.session.authicerState = state;
    },
    loadState: (req) => req.session.authicerState,
    clearState: (req) => {
      delete req.session.authicerState;
    },
    onExchange: async (req, res, result) => {
      if (result.kind === 'verify' && result.verified) {
        req.session.user = { email: result.external_login };
        return res.redirect('/dashboard');
      }
      if (result.kind === 'verify' && !result.verified) {
        return res.redirect('/login?device=unknown');
      }
      if (result.kind === 'register') {
        return res.redirect('/settings/security?registered=1');
      }
      res.redirect('/');
    },
  }),
);

app.use((err, req, res, next) => {
  if (err instanceof AuthicerIdpError) {
    console.error(err.code, err.message);
    return res.status(400).send(err.message);
  }
  next(err);
});
```

### Маршруты, которые создаёт `createExpressRouter`

Базовый префикс — тот, что вы передали в `app.use` (ниже `/auth/authicer`):

| Метод | Путь | Доступ | Действие |
|-------|------|--------|----------|
| `GET` | `/register` | Только с сессией App B | `beginRegister` → редирект на Authicer consent |
| `GET` | `/verify?login=…` | Публичный (логин) | `beginVerify` → редирект на consent |
| `GET` | `/callback` | Публичный (OAuth return) | Проверка `state`, `exchangeCode`, вызов `onExchange` |

Типичная разметка UI:

- Ссылка в **настройках безопасности** (после входа): `/auth/authicer/register`
- На **странице логина**: POST/GET на `/auth/authicer/verify?login=user@corp.local` (email лучше передавать с сервера после валидации формы, см. companion)

---

## Хуки `createExpressRouter`

| Хук | Тип | Обязательный | Описание |
|-----|-----|--------------|----------|
| `express` | `express` module | да | `require('express')` из приложения-хоста |
| `isAuthenticated` | `(req) => boolean` | да | Есть ли сессия App B |
| `getLogin` | `(req) => string \| null` | да | `external_login` для register (из сессии) |
| `getVerifyLogin` | `(req) => string` | да | Логин для verify (query `login`, body, сессия) |
| `saveState` | `(req, res, { state, intent }) => void` | да | Сохранить `state` (сессия, Redis, …) |
| `loadState` | `(req) => string \| null` | да | Прочитать сохранённый `state` |
| `onExchange` | `async (req, res, result) => void` | да | Установить сессию / редирект после обмена |
| `clearState` | `(req) => void` | нет | Удалить `state` после успешной проверки |
| `onUnauthenticated` | `(req, res) => void` | нет | Ответ при доступе к `/register` без сессии (по умолчанию 401) |

---

## Интеграция без Express

Если используете Fastify, Koa, Nest или другой фреймворк — вызывайте методы класса напрямую.

### 1. Register (пользователь уже вошёл)

```js
const { state, consentUrl } = idp.beginRegister({ login: user.email });
req.session.authicerState = state;
res.redirect(consentUrl);
```

### 2. Verify (страница логина)

```js
const login = String(req.body.email).trim();
const { state, consentUrl } = idp.beginVerify({ login });
req.session.authicerState = state;
res.redirect(consentUrl);
```

### 3. Callback

```js
const code = req.query.code;
const state = req.query.state;
idp.validateState(req.session.authicerState, state);
delete req.session.authicerState;

const result = await idp.exchangeCode(code);
// result.kind === 'register' | 'verify'
```

### Построение URL вручную

```js
const url = idp.buildConsentUrl({
  login: 'user@corp.local',
  intent: 'verify',
  state: AuthicerIdp.generateState(),
});
```

---

## Ответ `exchangeCode`

### Register (`intent=register`)

```json
{
  "status": "200",
  "kind": "register",
  "client_id": "app_…",
  "external_login": "user@corp.local",
  "fingerprint_registered": true,
  "device_id": "…",
  "verified": null
}
```

### Verify (`intent=verify`)

```json
{
  "status": "200",
  "kind": "verify",
  "client_id": "app_…",
  "external_login": "user@corp.local",
  "verified": true,
  "device_id": "…",
  "fingerprint_registered": null
}
```

При `verified: false` устройство не распознано — оставьте основной фактор (пароль, 2FA). Не создавайте полноценную сессию только по email с формы.

Рекомендуемая логика в `onExchange`:

```js
if (result.kind === 'verify' && result.verified) {
  // открыть сессию App B для result.external_login
}
if (result.kind === 'verify' && !result.verified) {
  // предупреждение, fallback на пароль
}
if (result.kind === 'register' && result.fingerprint_registered) {
  // показать успех в настройках безопасности
}
```

---

## Ошибки

### `AuthicerIdpError` (библиотека)

| `code` | Когда |
|--------|--------|
| `CONFIG` | Нет `baseUrl` / `clientId` / `clientSecret` / `redirectUri` или `hooks.express` |
| `VALIDATION` | Пустой `login`, неверный `intent` |
| `STATE_MISMATCH` | `state` в сессии не совпал с `?state=` в callback |
| `EXCHANGE` | Сеть, не-JSON, или ошибка API (см. `message`) |

Коды API Authicer при обмене: `IDP_INVALID_CLIENT`, `IDP_INVALID_CODE`, `IDP_CODE_EXPIRED`, `IDP_CONSENT_DENIED` и др. — [backend/docs/api-errors.md](../../backend/docs/api-errors.md).

```js
const { AuthicerIdpError } = require('authicer-idp');

try {
  await idp.exchangeCode(code);
} catch (err) {
  if (err instanceof AuthicerIdpError) {
    console.error(err.code, err.message);
  }
  throw err;
}
```

---

## Схема потока

```mermaid
sequenceDiagram
    participant U as Пользователь
    participant B as Бэкенд App B (authicer-idp)
    participant A as Authicer

    Note over B: verify: GET /auth/authicer/verify?login=...
    B->>B: beginVerify(), save state в сессии
    B->>U: 302 на /idp/consent
    U->>A: consent + fingerprint
    A->>U: 302 на redirect_uri?code&state
    U->>B: GET /callback
    B->>B: validateState()
    B->>A: POST /api/v1/idp/exchange (client_secret)
    A-->>B: verified / fingerprint_registered
    B->>U: сессия App B или отказ
```

---

## Чеклист перед продакшеном

- [ ] `client_secret` только в env / secret manager на сервере App B
- [ ] `register` только за middleware аутентификации App B
- [ ] `state` хранится на сервере (сессия), сравнивается в callback
- [ ] Redirect URI — HTTPS и точное совпадение с регистрацией в Authicer
- [ ] При `verified: false` не выдавать полный доступ только по введённому email
- [ ] Обработка истечения `code` (TTL ~300 с) — понятное сообщение пользователю
- [ ] Ротация секрета в Authicer при утечке

---

## API класса `AuthicerIdp`

### `constructor(options)`

- `baseUrl` — публичный origin Authicer
- `clientId`, `clientSecret`, `redirectUri`

### Статические и методы

| Метод | Описание |
|-------|----------|
| `AuthicerIdp.generateState()` | UUID для CSRF (`state`) |
| `buildConsentUrl({ login, intent, state? })` | Строка URL `/idp/consent` |
| `beginRegister({ login, state? })` | `{ intent, state, login, consentUrl }` |
| `beginVerify({ login, state? })` | то же для verify |
| `validateState(sessionState, queryState)` | Бросает `STATE_MISMATCH` при несовпадении |
| `exchangeCode(code)` | `POST /api/v1/idp/exchange`, Promise с телом ответа |
| `requireAuthenticated({ isAuthenticated, onUnauthenticated? })` | Express middleware |
| `createExpressRouter(hooks)` | Router: register / verify / callback |

### Экспорт пакета

```js
const { AuthicerIdp, AuthicerIdpError } = require('authicer-idp');
```

---

## Связанные материалы

| Документ | Содержание |
|----------|------------|
| [docs/api/oauth-idp.md](../../docs/api/oauth-idp.md) | Протокол, curl, виджет `authicer-button.js` |
| [examples/rocketchat/companion](../../examples/rocketchat/companion/) | Рабочий Express + EJS demo |
| [examples/rocketchat/companion/TESTING.md](../../examples/rocketchat/companion/TESTING.md) | E2E сценарии |

Для стеков на Python отдельный SDK пока не входит в репозиторий; контракт server-to-server тот же: `POST /api/v1/idp/exchange` с полями из раздела «Ответ `exchangeCode`» в [oauth-idp.md](../../docs/api/oauth-idp.md).
