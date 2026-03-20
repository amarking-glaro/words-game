from __future__ import annotations

import asyncio
import logging
import os
from asyncio import Queue

import yaml
from aiohttp import TCPConnector, web
from aiohttp.client import ClientSession
from app.auth.http_server import create_auth_app
from app.context import BotContext
from app.handlers.event_handler import BackendEventHandler
from app.handlers.tg_handler import TGUpdateHandler
from app.rabbit.consumer import RabbitConsumer
from app.rabbit.publisher import RabbitPublisher
from app.tg_api.accessor import TGApiAccessor
from app.tg_api.poller import Poller

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

def read_secret(name: str) -> str:
    file_path = os.getenv(f"{name}_FILE")
    if file_path:
        with open(file_path) as f:
            return f.read().strip()
    value = os.getenv(name)
    if not value:
        raise RuntimeError(
            f"Secret '{name}' not found: "
            f"set {name}_FILE (Swarm) or {name} (dev)"
        )
    return value

async def dispatch_loop(ctx: BotContext) -> None:
    """Единственный воркер, который читает из внутренней очереди и вызывает
    нужный handler. Обеспечивает последовательную обработку всех событий
    независимо от источника (TG или RabbitMQ).
    """
    while True:
        item = await ctx.queue.get()
        try:
            source = item[0]
            if source == "tg":
                # ("tg", UpdateObject)
                await ctx.tg_handler.handle(item[1])
                # ("rabbit", routing_key, event_dataclass)
            elif source == "rabbit":
                _, routing_key, event, raw_message = item
                try:
                    await ctx.event_handler.handle(routing_key, event)
                    await raw_message.ack()
                except Exception:
                    await raw_message.nack(requeue=False)
                    logger.exception(
                        "dispatch_loop: failed to handle rabbit event"
                    )
            else:
                logger.warning("Unknown queue item source: %s", source)
        except Exception:
            logger.exception("dispatch_loop: unhandled error")
        finally:
            ctx.queue.task_done()


async def main() -> None:
    config_path = os.path.join(
        os.path.dirname(os.path.realpath(__file__)), "config.yml"
    )
    with open(config_path) as f:
        raw_config = yaml.safe_load(f)
    broker = raw_config["broker"]
    bot_token = read_secret("TG_BOT_TOKEN")
    rabbit_password = read_secret("RABBIT_PASSWORD")
    jwt_secret = read_secret("MINI_APP_JWT_SECRET")
    rabbit_url = (
        f"amqp://{broker['user']}:{rabbit_password}"
        f"@{broker['host']}:{broker['port']}/"
    )
    ctx = BotContext(
        tg_token=bot_token,
        tg_api_path=os.environ.get(
            "TG_API_PATH", "https://api.telegram.org/bot"
        ),
        tg_poll_timeout=int(os.environ.get("TG_POLL_TIMEOUT", "25")),
        rabbit_url=rabbit_url,
        queue=Queue(),
    )

    auth_app = create_auth_app(bot_token=bot_token, jwt_secret=jwt_secret)
    auth_runner = web.AppRunner(auth_app)
    await auth_runner.setup()
    auth_port = int(os.environ.get("AUTH_PORT", "8081"))
    await web.TCPSite(auth_runner, "0.0.0.0", auth_port).start()
    logger.info("Auth server started on port %d", auth_port)

    session = ClientSession(connector=TCPConnector(ssl=False))
    try:
        tg_accessor = TGApiAccessor(ctx, session)
        publisher = RabbitPublisher(ctx)
        consumer = RabbitConsumer(ctx)
        mini_app_url = os.environ.get("MINI_APP_URL", "")
        tg_handler = TGUpdateHandler(ctx, mini_app_url=mini_app_url)
        event_handler = BackendEventHandler(ctx)

        ctx.tg_accessor = tg_accessor
        ctx.publisher = publisher
        ctx.tg_handler = tg_handler
        ctx.event_handler = event_handler

        await publisher.connect()
        await consumer.connect()

        poller = Poller(ctx)
        poller.start()

        dispatch_task = asyncio.create_task(
            dispatch_loop(ctx), name="dispatch_loop"
        )
        logger.info("Bot started")
        try:
            await dispatch_task
        except asyncio.CancelledError:
            pass
        finally:
            logger.info("Shutting down...")
            await poller.stop()
            await consumer.disconnect()
            await publisher.disconnect()
            logger.info("Bot stopped")
    finally:
        await session.close()
        await auth_runner.cleanup()


if __name__ == "__main__":
    asyncio.run(main())
