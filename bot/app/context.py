from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.handlers.event_handler import BackendEventHandler
    from app.handlers.tg_handler import TGUpdateHandler
    from app.rabbit.publisher import RabbitPublisher
    from app.tg_api.accessor import TGApiAccessor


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
    # chat_id -> telegram_id of player who submitted the current word (voting phase)
    active_word_authors: dict[int, int] = field(default_factory=dict)
    users: dict[int, str] = field(default_factory=dict)  # telegram_id -> display name

    tg_accessor: TGApiAccessor | None = None
    publisher: RabbitPublisher | None = None
    tg_handler: TGUpdateHandler | None = None
    event_handler: BackendEventHandler | None = None
