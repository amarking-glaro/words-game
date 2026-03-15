from __future__ import annotations

from logging import getLogger
from typing import TYPE_CHECKING, Awaitable, Callable

import aio_pika
import aio_pika.abc
from aio_pika import DeliveryMode, ExchangeType, Message

from app.store.rabbit.messages import (
    BaseMessage,
    IncomingKey,
    OutgoingKey,
    deserialize_incoming,
)

if TYPE_CHECKING:
    from app.web.app import Application


HandlerType = Callable[[BaseMessage], Awaitable[None]]


class RabbitAccessor:
    EXCHANGE_NAME = "game_events"
    INCOMING_QUEUE = "backend_commands"
    RECONNECT_DELAY = 5

    def __init__(self, app: "Application") -> None:
        self.app = app
        self.logger = getLogger(__name__)
        self._connection: aio_pika.abc.AbstractRobustConnection | None = None
        self._channel: aio_pika.abc.AbstractChannel | None = None
        self._exchange: aio_pika.abc.AbstractExchange | None = None
        self._handlers: dict[str, HandlerType] = {}

    async def start(self) -> None:
        await self._connect()
        await self._declare_topology()
        await self._start_consuming()
        self.logger.info("RabbitMQ accessor started")

    async def stop(self) -> None:
        if self._channel and not self._channel.is_closed:
            await self._channel.close()
        if self._connection and not self._connection.is_closed:
            await self._connection.close()
        self.logger.info("RabbitMQ accessor stopped")

    async def _connect(self) -> None:
        broker_config = self.app.config.broker
        url = f"amqp://{broker_config.user}:{broker_config.password}@{broker_config.host}:{broker_config.port}/"
        self._connection = await aio_pika.connect_robust(
            url,
            reconnect_interval=self.RECONNECT_DELAY,
        )
        self._channel = await self._connection.channel()

        await self._channel.set_qos(prefetch_count=1)

        self.logger.info(f"Connected to RabbitMQ: {url}")

    async def _declare_topology(self) -> None:
        assert self._channel is not None

        self._exchange = await self._channel.declare_exchange(
            self.EXCHANGE_NAME,
            ExchangeType.TOPIC,
            durable=True,
        )

        incoming_queue = await self._channel.declare_queue(
            self.INCOMING_QUEUE,
            durable=True,
            arguments={
                "x-message-ttl": 3_600_000,
            },
        )

        for key in IncomingKey:
            await incoming_queue.bind(self._exchange, routing_key=key.value)

        self.logger.info(
            f"Declared exchange '{self.EXCHANGE_NAME}', queue '{self.INCOMING_QUEUE}' with {len(IncomingKey)} bindings",
        )

    async def _start_consuming(self) -> None:
        assert self._channel is not None

        queue = await self._channel.get_queue(self.INCOMING_QUEUE)
        await queue.consume(self._on_message)
        self.logger.info(f"Started consuming from '{self.INCOMING_QUEUE}'")

    async def _on_message(
        self,
        message: aio_pika.abc.AbstractIncomingMessage,
    ) -> None:
        routing_key = message.routing_key or ""

        async with message.process(requeue=False):
            try:
                payload = deserialize_incoming(routing_key, message.body)
                if payload is None:
                    self.logger.warning(
                        f"Unknown routing key: {routing_key} — skipping",
                    )
                    return

                handler = self._handlers.get(routing_key)
                if handler is None:
                    self.logger.warning(
                        f"No handler for key: {routing_key} — skipping",
                    )
                    return

                self.logger.debug(f"Handling '{routing_key}': {payload}")
                await handler(payload)

            except Exception:
                self.logger.exception(
                    f"Error handling message with routing_key='{routing_key}'"
                )
                raise

    def register(self, key: IncomingKey, handler: HandlerType) -> None:
        if key.value in self._handlers:
            raise RuntimeError(f"Handler for '{key.value}' already registered")
        self._handlers[key.value] = handler
        self.logger.debug(f"Registered handler for '{key.value}'")

    async def publish(
        self,
        routing_key: OutgoingKey,
        event: BaseMessage,
    ) -> None:
        assert self._exchange is not None, "RabbitAccessor not started"

        body = event.to_json().encode()

        await self._exchange.publish(
            Message(
                body=body,
                delivery_mode=DeliveryMode.PERSISTENT,
                content_type="application/json",
            ),
            routing_key=routing_key.value,
        )

        self.logger.debug(f"Published '{routing_key.value}': {len(body)} bytes")
