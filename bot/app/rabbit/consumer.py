from __future__ import annotations

import json
from logging import getLogger
from typing import TYPE_CHECKING

import aio_pika
import aio_pika.abc
from aio_pika import ExchangeType
from app.rabbit.messages import (
    BaseMessage,
    ErrorEvent,
    GameCancelledEvent,
    GameFinishedEvent,
    GameStartedEvent,
    GameStoppedEvent,
    OutgoingKey,
    PlayerJoinedEvent,
    RoundResultEvent,
    RoundStartedEvent,
    WordSubmitResultEvent,
)

if TYPE_CHECKING:
    from app.context import BotContext

EXCHANGE_NAME = "game_events"
BOT_QUEUE_NAME = "bot_events"

# десериализация входящих событий
OUTGOING_SCHEMA: dict[str, type[BaseMessage]] = {
    OutgoingKey.GAME_STARTED: GameStartedEvent,
    OutgoingKey.GAME_FINISHED: GameFinishedEvent,
    OutgoingKey.GAME_STOPPED: GameStoppedEvent,
    OutgoingKey.GAME_CANCELLED: GameCancelledEvent,
    OutgoingKey.ROUND_STARTED: RoundStartedEvent,
    OutgoingKey.WORD_SUBMIT_RESULT: WordSubmitResultEvent,
    OutgoingKey.ROUND_RESULT: RoundResultEvent,
    OutgoingKey.PLAYER_JOINED: PlayerJoinedEvent,
    OutgoingKey.ERROR: ErrorEvent,
}


class RabbitConsumer:
    def __init__(self, ctx: BotContext) -> None:
        self.ctx = ctx
        self.logger = getLogger(__name__)
        self._connection: aio_pika.abc.AbstractRobustConnection | None = None
        self._channel: aio_pika.abc.AbstractChannel | None = None

    async def connect(self) -> None:
        self._connection = await aio_pika.connect_robust(
            self.ctx.rabbit_url,
            reconnect_interval=5,
        )
        self._channel = await self._connection.channel()
        await self._channel.set_qos(prefetch_count=1)

        exchange = await self._channel.declare_exchange(
            EXCHANGE_NAME,
            ExchangeType.TOPIC,
            durable=True,
        )
        queue = await self._channel.declare_queue(
            BOT_QUEUE_NAME,
            durable=True,
            arguments={"x-message-ttl": 3600000},
        )
        # подписаться на все исходящие ключи бэкенда
        for key in OutgoingKey:
            await queue.bind(exchange, routing_key=key.value)

        await queue.consume(self._on_message)
        self.logger.info(
            "RabbitConsumer connected, listening on '%s'", BOT_QUEUE_NAME
        )

    async def disconnect(self) -> None:
        if self._channel and not self._channel.is_closed:
            await self._channel.close()
        if self._connection and not self._connection.is_closed:
            await self._connection.close()
        self.logger.info("RabbitConsumer disconnected")

    async def _on_message(
        self,
        message: aio_pika.abc.AbstractIncomingMessage,
    ) -> None:
        routing_key = message.routing_key or ""
        try:
            schema = OUTGOING_SCHEMA.get(routing_key)
            if schema is None:
                self.logger.warning(
                    "Unknown routing key: %s — skipping", routing_key
                )
                await message.ack()
                return

            event = schema.from_dict(json.loads(message.body))
            # ACK не делаем — кладём message в очередь вместе с event,
            # dispatch_loop сделает ACK после успешной обработки
            await self.ctx.queue.put(("rabbit", routing_key, event, message))

        except Exception:
            self.logger.exception(
                "Failed to deserialize rabbit message key='%s'", routing_key
            )
            await message.nack(requeue=False)
