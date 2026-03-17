# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Game overview

"Игра в слова" — Telegram group word-chain game. Players take turns naming words starting with the last letter of the previous word. Each word is voted on by the group; rejected or timed-out players are eliminated. Last player standing wins.

## Commands

All commands use `uv` as the package manager.

```bash
# Linting and formatting
uv run ruff check .
uv run ruff format .

# Tests (all)
uv run pytest tests/

# Single test file or test
uv run pytest tests/test_game/test_create.py
uv run pytest tests/test_game/test_create.py::test_function_name

# Run backend locally (requires Postgres + RabbitMQ)
cd backend && python main.py

# Run bot locally (requires RabbitMQ)
cd bot && python main.py

# Run full stack via Docker Compose
cd deploy && docker-compose up --build

# Database migrations
cd backend && alembic upgrade head
cd backend && alembic revision --autogenerate -m "description"
```

## Architecture

The project is two independent services communicating exclusively through **RabbitMQ**:

```
Telegram ←→ bot/ ←→ RabbitMQ ←→ backend/ ←→ PostgreSQL
```

### bot/ — Telegram interface

Entry point: [bot/main.py](bot/main.py). All shared state lives in `BotContext` ([bot/app/context.py](bot/app/context.py)):
- `active_rounds: dict[int, ActiveRound]` — maps `chat_id` → current round info (used to track whose turn it is and measure response time)
- `users: dict[int, str]` — in-memory telegram_id → display name cache

The dispatch loop (`dispatch_loop` in main.py) serialises all events from a single `asyncio.Queue` regardless of source (Telegram or RabbitMQ).

| Component | Responsibility |
|---|---|
| `Poller` (tg_api/poller.py) | Long-polls Telegram, puts `("tg", update)` onto the queue |
| `TGUpdateHandler` (handlers/tg_handler.py) | Converts Telegram messages/callbacks → `IncomingKey` commands published to RabbitMQ |
| `RabbitConsumer` (rabbit/consumer.py) | Subscribes to backend events, puts `("rabbit", key, event, raw_msg)` onto the queue |
| `BackendEventHandler` (handlers/event_handler.py) | Converts `OutgoingKey` events → Telegram messages/keyboards |
| `RabbitPublisher` (rabbit/publisher.py) | Publishes commands to backend exchange |

### backend/ — Game logic

Entry point: [backend/main.py](backend/main.py). An `aiohttp` app set up in [backend/app/web/app.py](backend/app/web/app.py).

| Component | Responsibility |
|---|---|
| `GameHandlers` (game/game_handlers.py) | Core orchestrator: consumes `IncomingKey` commands, calls `GameAccessor`, publishes `OutgoingKey` events |
| `RoundScheduler` (game/scheduler.py) | Tracks round deadlines with `asyncio`; fires `handle_round_timeout` when a deadline expires |
| `Store` (store/store.py) | Aggregates `GameAccessor`, `RabbitAccessor`, `AdminAccessor` |
| `GameAccessor` (store/game/accessor.py) | All DB operations for game logic |
| `RabbitAccessor` (store/rabbit/accessor.py) | Publishes outgoing events to RabbitMQ |

The backend also exposes an HTTP API (aiohttp-apispec, Swagger at `/docs`) for admin operations.

### RabbitMQ message contract

Both services share the same dataclass definitions in their own `app/rabbit/messages.py` — **keep them in sync manually** when changing the protocol.

**Bot → Backend** (`IncomingKey`):
- `game.create`, `game.join`, `game.start`
- `round.word_submit`, `round.vote`

**Backend → Bot** (`OutgoingKey`):
- `game.started`, `game.finished`
- `round.started`, `word.submit_result`, `round.result`
- `player.joined`, `error`

### Database models

Defined in [backend/app/store/database/models.py](backend/app/store/database/models.py).

**Game state machine**: `waiting → answering → voting → paused → finished`
**Round state machine**: `waiting_word → voting → timeout → done`

Key relationships: `Chat` → `Game` → `Player` (references `TgUser`) → `Word` → `Vote`; `Game` → `Round` (references current `Player` and submitted `Word`).

`Rule` (per-chat): configures `answer_delay` (default 30s), `vote_delay` (default 20s), `vote_threshold` (default 0.5).

## Configuration

Each service reads its own `config.yml` at startup. Secrets are injected via environment variables (`TG_BOT_TOKEN`, `RABBIT_PASSWORD`, `DB_PASSWORD`). Docker Swarm secrets are supported via the `_FILE` suffix (e.g. `TG_BOT_TOKEN_FILE`).

RabbitMQ exchange/queue topology is pre-declared via [infra/rabbitmq/definitions.json](infra/rabbitmq/definitions.json).

## Testing

Tests live in [tests/](tests/) and use `pytest-asyncio` (`asyncio_mode = auto`). The `application` fixture (session-scoped) wires up the backend app against a real database; the `clear_db` fixture (autouse) truncates all tables after each test via `TRUNCATE ... RESTART IDENTITY CASCADE`. Test DB config is in [tests/config.yml](tests/config.yml). Testcontainers is available for spinning up services.

## Code style

Ruff with a strict config (80-char lines, double quotes, Google docstring convention). Only `I`, `RUF022`, `RUF023` rules are auto-fixable. Russian text in comments, strings, and docstrings is intentional and expected (`RUF001`/`RUF002`/`RUF003` are disabled).
