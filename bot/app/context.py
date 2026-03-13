from __future__ import annotations

import asyncio
from dataclasses import dataclass, field

from bot.app.tg_api import TGApiAccessor
from bot.app.rabbit import RabbitPublisher
from bot.app.handlers import TGUpdateHandler
from bot.app.handlers import BackendEventHandler


@dataclass
class BotContext:
    tg_token: str
    tg_api_path: str
    tg_poll_timeout: int
    rabbit_url: str

    queue: asyncio.Queue = field(default_factory=asyncio.Queue)

    tg_accessor: TGApiAccessor | None = None  # TGApiAccessor
    publisher: RabbitPublisher | None = None  # RabbitPublisher
    tg_handler: TGUpdateHandler | None = None  # TGUpdateHandler
    event_handler: BackendEventHandler | None = None  # BackendEventHandler
