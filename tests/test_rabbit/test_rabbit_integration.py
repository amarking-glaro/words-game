import asyncio

import aio_pika
import pytest
from app.store.rabbit.accessor import RabbitAccessor
from app.store.rabbit.messages import GameCreateCommand, IncomingKey
from testcontainers.rabbitmq import RabbitMqContainer

from tests.test_rabbit.common import _make_app


@pytest.mark.integration
async def test_publish_and_consume_roundtrip():
    with RabbitMqContainer("rabbitmq:3-management") as rmq:
        app = _make_app()
        app.config.broker.host = rmq.get_container_host_ip()
        app.config.broker.port = rmq.get_exposed_port(5672)
        app.config.broker.user = rmq.username
        app.config.broker.password = rmq.password

        received: list[GameCreateCommand] = []

        async def handler(msg: GameCreateCommand) -> None:
            received.append(msg)

        acc = RabbitAccessor(app)
        acc.register(IncomingKey.GAME_CREATE, handler)
        await acc.start()

        try:
            cmd = GameCreateCommand(chat_id=1, chat_type="group", created_by=42, username=None, firstname="Test")
            conn = await aio_pika.connect(
                f"amqp://{app.config.broker.user}:{app.config.broker.password}"
                f"@{app.config.broker.host}:{app.config.broker.port}/"
            )
            ch = await conn.channel()
            exchange = await ch.get_exchange(RabbitAccessor.EXCHANGE_NAME)
            await exchange.publish(
                aio_pika.Message(cmd.to_json().encode()),
                routing_key=IncomingKey.GAME_CREATE.value,
            )
            await conn.close()

            await asyncio.sleep(0.5)
            assert len(received) == 1
            assert received[0].chat_id == 1
        finally:
            await acc.stop()
