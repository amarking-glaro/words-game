from __future__ import annotations

import asyncio
from logging import getLogger
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.context import BotContext

logger = getLogger(__name__)


class Poller:
    def __init__(self, ctx: "BotContext") -> None:
        self.ctx = ctx
        self._task: asyncio.Task | None = None

    def start(self) -> None:
        self._task = asyncio.create_task(self._poll_loop(), name="tg_poller")
        logger.info("Poller started")

    async def stop(self) -> None:
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        logger.info("Poller stopped")

    async def _poll_loop(self) -> None:
        offset: int | None = None

        while True:
            try:
                response = await self.ctx.tg_accessor.get_updates_in_objects(
                    offset=offset,
                    timeout=self.ctx.tg_poll_timeout,
                )

                if not response.ok or not response.result:
                    continue

                for update in response.result:
                    await self.ctx.queue.put(("tg", update))
                    logger.debug("Queued TG update_id=%d", update.update_id)

                # offset = последний update_id + 1 - подтверждаем получение
                offset = response.result[-1].update_id + 1

            except asyncio.CancelledError:
                raise
            except Exception:
                # любая сетевая ошибка - подождать и продолжить
                # offset не сбрасываем - получим те же updates снова
                logger.exception("Poller error, retrying in 3s")
                await asyncio.sleep(3)
