from unittest.mock import AsyncMock, MagicMock


def _make_app() -> MagicMock:
    """Создание поддельного приложения для RabbitAccessor."""
    app = MagicMock()
    app.config.broker.host = "localhost"
    app.config.broker.port = 5672
    app.config.broker.user = "guest"
    app.config.broker.password = "guest"
    return app


def _make_channel_mock() -> tuple[AsyncMock, AsyncMock, AsyncMock]:
    """
    Полный mock aio_pika-канала.
    queue.get_queue() возвращает тот же объект очереди, что и declare_queue().
    """
    channel = AsyncMock()
    channel.is_closed = False

    queue = AsyncMock()
    queue.bind = AsyncMock()
    queue.consume = AsyncMock()

    exchange = AsyncMock()
    exchange.publish = AsyncMock()

    channel.declare_exchange = AsyncMock(return_value=exchange)
    channel.declare_queue = AsyncMock(return_value=queue)
    channel.get_queue = AsyncMock(return_value=queue)
    channel.set_qos = AsyncMock()

    return channel, queue, exchange
