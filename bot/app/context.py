from __future__ import annotations

import asyncio
from dataclasses import dataclass, field


@dataclass
class BotContext:
    tg_token: str
    tg_api_path: str
    tg_poll_timeout: int
    rabbit_url: str

    queue: asyncio.Queue = field(default_factory=asyncio.Queue)

    tg_accessor: object | None = None  # TGApiAccessor
    publisher: object | None = None  # RabbitPublisher
    tg_handler: object | None = None  # TGUpdateHandler
    event_handler: object | None = None  # BackendEventHandler
