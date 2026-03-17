import json
from unittest.mock import AsyncMock, MagicMock, patch

import aio_pika
import pytest
from app.store.rabbit.accessor import RabbitAccessor
from app.store.rabbit.messages import (
    GameCreateCommand,
    IncomingKey,
    OutgoingKey,
    WordSubmitResultEvent,
)

from tests.test_rabbit.common import _make_app, _make_channel_mock


@pytest.mark.unit
class TestRabbitAccessorUnit:
    @pytest.fixture
    def accessor(self) -> RabbitAccessor:
        return RabbitAccessor(_make_app())

    @pytest.fixture
    def started_accessor(self) -> RabbitAccessor:
        acc = RabbitAccessor(_make_app())
        channel, queue, exchange = _make_channel_mock()
        acc._channel = channel
        acc._exchange = exchange
        return acc

    async def test_register_handler_stores_it(self, accessor: RabbitAccessor):
        handler = AsyncMock()
        accessor.register(IncomingKey.GAME_CREATE, handler)
        assert accessor._handlers[IncomingKey.GAME_CREATE.value] is handler

    async def test_register_duplicate_raises(self, accessor: RabbitAccessor):
        accessor.register(IncomingKey.GAME_CREATE, AsyncMock())
        with pytest.raises(RuntimeError, match="already registered"):
            accessor.register(IncomingKey.GAME_CREATE, AsyncMock())

    async def test_publish_sends_json_body(self, started_accessor: RabbitAccessor):
        event = WordSubmitResultEvent(
            game_id=1,
            chat_id=100,
            round_id=5,
            word_id=10,
            word="apple",
            author_telegram_id=111,
            vote_deadline_at="2025-01-01T00:00:30+00:00",
        )

        await started_accessor.publish(OutgoingKey.WORD_SUBMIT_RESULT, event)
        exchange = started_accessor._exchange
        exchange.publish.assert_awaited_once()

        call_args = exchange.publish.call_args
        published_msg = call_args.args[0]
        routing_key = call_args.kwargs.get(
            "routing_key",
            call_args.args[1] if len(call_args.args) > 1 else None,
        )

        payload = json.loads(published_msg.body)
        assert payload["word"] == "apple"
        assert payload["game_id"] == 1
        assert routing_key == OutgoingKey.WORD_SUBMIT_RESULT.value

    async def test_publish_raises_if_not_started(self, accessor: RabbitAccessor):
        with pytest.raises(AssertionError):
            await accessor.publish(OutgoingKey.ERROR, MagicMock(to_json=lambda: "{}"))

    async def test_on_message_calls_registered_handler(self, accessor: RabbitAccessor):
        handler = AsyncMock()
        accessor.register(IncomingKey.GAME_CREATE, handler)

        cmd = GameCreateCommand(
            chat_id=100,
            chat_type="group",
            created_by=111,
            username="alice",
            firstname="Alice",
        )

        raw_msg = MagicMock()
        raw_msg.routing_key = IncomingKey.GAME_CREATE.value
        raw_msg.body = cmd.to_json().encode()
        raw_msg.process = MagicMock(return_value=AsyncMock())

        await accessor._on_message(raw_msg)

        handler.assert_awaited_once()
        received: GameCreateCommand = handler.call_args.args[0]
        assert received.firstname == "Alice"

    async def test_on_message_unknown_routing_key_skipped(self, accessor: RabbitAccessor):
        raw_msg = MagicMock()
        raw_msg.routing_key = "unknown.key"
        raw_msg.body = b"{}"
        raw_msg.process = MagicMock(return_value=AsyncMock())
        await accessor._on_message(raw_msg)

    async def test_on_message_no_handler_skipped(self, accessor: RabbitAccessor):
        cmd = GameCreateCommand(chat_id=1, chat_type="group", created_by=1, username=None, firstname="X")
        raw_msg = MagicMock()
        raw_msg.routing_key = IncomingKey.GAME_CREATE.value
        raw_msg.body = cmd.to_json().encode()
        raw_msg.process = MagicMock(return_value=AsyncMock())
        await accessor._on_message(raw_msg)

    async def test_start_connects_and_declares_topology(self, accessor: RabbitAccessor):
        channel, queue, exchange = _make_channel_mock()
        conn = AsyncMock()
        conn.is_closed = False
        conn.channel = AsyncMock(return_value=channel)

        with patch("aio_pika.connect_robust", return_value=conn) as mock_connect:
            await accessor.start()

        mock_connect.assert_awaited_once()
        channel.declare_exchange.assert_awaited_once_with(
            RabbitAccessor.EXCHANGE_NAME,
            pytest.importorskip("aio_pika").ExchangeType.TOPIC,
            durable=True,
        )
        channel.declare_queue.assert_awaited_once()
        queue.consume.assert_awaited_once()

    async def test_stop_closes_channel_and_connection(self, accessor: RabbitAccessor):
        channel = AsyncMock()
        channel.is_closed = False
        conn = AsyncMock()
        conn.is_closed = False

        accessor._channel = channel
        accessor._connection = conn

        await accessor.stop()
        channel.close.assert_awaited_once()
        conn.close.assert_awaited_once()
