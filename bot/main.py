from __future__ import annotations

import asyncio
import logging
import os
from asyncio import Queue

from aiohttp import TCPConnector
from aiohttp.client import ClientSession

from app.context import BotContext
from app.tg_api.accessor import TGApiAccessor
from app.tg_api.poller import Poller


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


async def dispatch_loop(ctx: BotContext) -> None:
    """
    Единственный воркер, который читает из внутренней очереди и вызывает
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
    ctx = BotContext(
        tg_token=os.environ["TG_BOT_TOKEN"],
        tg_api_path=os.environ.get(
            "TG_API_PATH", "https://api.telegram.org/bot"
        ),
        tg_poll_timeout=int(os.environ.get("TG_POLL_TIMEOUT", "25")),
        rabbit_url=os.environ["RABBITMQ_URL"],
        queue=Queue(),
    )

    session = ClientSession(connector=TCPConnector(ssl=False))
    tg_accessor = TGApiAccessor(ctx, session)

    ctx.tg_accessor = tg_accessor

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
        await session.close()
        logger.info("Bot stopped")


if __name__ == "__main__":
    asyncio.run(main())
