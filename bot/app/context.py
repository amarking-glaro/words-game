from __future__ import annotations

import asyncio
from dataclasses import dataclass, field

from bot.app.handlers import BackendEventHandler, TGUpdateHandler
from bot.app.rabbit import RabbitPublisher
from bot.app.tg_api import TGApiAccessor


@dataclass
class ActiveRound:
    game_id: int
    round_id: int
    current_telegram_id: int
    started_at_ms: float


@dataclass
class BotContext:
    tg_token: str
    tg_api_path: str
    tg_poll_timeout: int
    rabbit_url: str

    queue: asyncio.Queue = field(default_factory=asyncio.Queue)
    active_rounds: dict[int, ActiveRound] = field(default_factory=dict)

    tg_accessor: TGApiAccessor | None = None
    publisher: RabbitPublisher | None = None
    tg_handler: TGUpdateHandler | None = None
    event_handler: BackendEventHandler | None = None
