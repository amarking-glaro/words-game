from __future__ import annotations

from logging import getLogger
from typing import TYPE_CHECKING

import aio_pika
import aio_pika.abc
from aio_pika import DeliveryMode, ExchangeType, Message

from bot.app.rabbit.messages import BaseMessage, IncomingKey

if TYPE_CHECKING:
    from app.context import BotContext


EXCHANGE_NAME = "game_events"


class RabbitPublisher:
    def __init__(self, ctx: "BotContext") -> None:
        self.ctx = ctx
        self.logger = getLogger(__name__)
        self._connection: aio_pika.abc.AbstractRobustConnection | None = None
        self._channel: aio_pika.abc.AbstractChannel | None = None
        self._exchange: aio_pika.abc.AbstractExchange | None = None

    async def connect(self) -> None:
        self._connection = await aio_pika.connect_robust(
            self.ctx.rabbit_url,
            reconnect_interval=5,
        )
        self._channel = await self._connection.channel()
        self._exchange = await self._channel.declare_exchange(
            EXCHANGE_NAME,
            ExchangeType.TOPIC,
            durable=True,
        )
        self.logger.info("RabbitPublisher connected")

    async def disconnect(self) -> None:
        if self._channel and not self._channel.is_closed:
            await self._channel.close()
        if self._connection and not self._connection.is_closed:
            await self._connection.close()
        self.logger.info("RabbitPublisher disconnected")

    async def publish(self, key: IncomingKey, command: BaseMessage) -> None:
        assert self._exchange is not None, "RabbitPublisher not connected"
        body = command.to_json().encode()
        await self._exchange.publish(
            Message(
                body=body,
                delivery_mode=DeliveryMode.PERSISTENT,
                content_type="application/json",
            ),
            routing_key=key.value,
        )
        self.logger.debug(
            "Published command '%s': %d bytes", key.value, len(body)
        )
