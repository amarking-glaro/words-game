---
name: adding-api-endpoint
description: Добавляет новую API-ручку в проект: эндпоинт, entity (server/client/normalize), мок в mock/. Опирается на контракт из скриншота Postman при наличии. Использовать при запросе добавить ручку, новый эндпоинт, новый API, контракт из Postman, скриншот Postman, или когда пользователь прикладывает скриншот с методом/URL/телом запроса и ответа.
---

# Добавление новой API-ручки

Все правила API-слоя — в **`.cursor/rules/api.mdc`**. Следовать им без исключений.

## Контракт из Postman

Если пользователь прислал **скриншот Postman** (или описание контракта):
- Определить по скриншоту: **method** (GET/POST/…), **URL path**, **тело запроса** (если есть), **тело ответа** (структура и типы).
- Опираться на этот контракт при создании типов в `server.ts` и при формировании мока. Если на скриншоте виден JSON — типы должны ему соответствовать (snake_case для сервера, при необходимости camelCase в client после нормализации).

## Чеклист

Выполнять по порядку.

### 1. Эндпоинт

- **`config/api/endpoints.ts`**: добавить запись в `ENDPOINTS` через `createApiEndpoint(path, method)`. Ключ — в camelCase (например `getProfile`, `submitScore`).
- **`config/api/readyState.ts`**: добавить тот же ключ в `API_READY_STATE`. **По умолчанию значение `false`** (ручка идёт в мок), если пользователь явно не попросил включить бэкенд (`true`).
- **`config/api/queryKeys.ts`**: для GET-запросов — добавить в `QUERY_KEYS` функцию, возвращающую массив (например `users: () => ['users'] as const`); для мутаций (POST/PUT/DELETE) — в `MUTATION_KEYS` (например `auth: () => ['auth'] as const`). В коде использовать вызов: `QUERY_KEYS.users()`, `MUTATION_KEYS.auth()`.

### 2. Entity

- Выбрать имя сущности по смыслу ручки (например `users`, `game`, `profile`). Если сущность уже есть — добавить типы/нормализаторы в неё.
- **`entities/<name>/server.ts`**: типы запроса и ответа **как приходят с API** (snake_case, структура контракта). Для ответа в обёртке использовать `TApiResponse<T>` из `store/globals/api/types.ts` где уместно.
- **`entities/<name>/client.ts`**: типы для приложения (camelCase при необходимости, только нужные поля).
- **`entities/<name>/normalize.ts`**: функции `normalize*` (server → client). Именование: `normalizeWordList`, `normalizeAuth` и т.д.
- **`entities/<name>/index.ts`**: реэкспорт `client`, `normalize`, `server`.

### 3. Мок

- **`mock/<name>.ts`** (или существующий файл в `mock/`): данные, соответствующие **серверным** типам из `entities/<name>/server.ts`. Экспортировать константу (например `AUTH_MOCK`, `GAME_MOCK`). При динамическом моке (как в `game`) — экспортировать функцию, возвращающую данные в формате server.
- В **`mock/index.ts`** при необходимости добавить реэкспорт.

## Именование

- Ключ эндпоинта: camelCase (`getMe`, `submitResults`).
- Entity: имя папки в `entities/` — по домену (`users`, `game`, `profile`).
- Мок-файл: `mock/<entity>.ts` или один файл с несколькими моками; константы в UPPER_SNAKE_CASE (`AUTH_MOCK`, `PROFILE_MOCK`).
- Нормализаторы: `normalize` + сущность в camelCase (`normalizeAuth`, `normalizeProfile`).

## Напоминание

- **API_READY_STATE по умолчанию `false`** для новой ручки, если пользователь не сказал иное.
- Контракт из скриншота Postman — источник истины для `server.ts` и мока.
- Не использовать серверные типы в UI — только после нормализации в client-типы.
