from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from logging import getLogger
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.web.app import Application

POLL_INTERVAL = 10


class RoundScheduler:
    def __init__(self, app: "Application") -> None:
        self.app = app
        self.logger = getLogger(__name__)
        self._scheduled: set[int] = set()
        self._poll_task: asyncio.Task | None = None

    @property
    def _handlers(self):
        return self.app.game_handlers

    async def start(self) -> None:
        await self._recover()
        self._poll_task = asyncio.create_task(
            self._poll_loop(), name="scheduler_poll"
        )
        self.logger.info("RoundScheduler started")

    async def stop(self) -> None:
        if self._poll_task:
            self._poll_task.cancel()
            try:
                await self._poll_task
            except asyncio.CancelledError:
                pass
        self.logger.info("RoundScheduler stopped")

    async def _recover(self) -> None:
        active = await self.app.store.game.recover_active_games()
        for row in active:
            self._schedule_round(row["round_id"], row["deadline_at"])
        self.logger.info(
            f"RoundScheduler recovered {len(active)} active round(s)"
        )

    def schedule(self, round_id: int, deadline_at: datetime) -> None:
        self._schedule_round(round_id, deadline_at)

    def _schedule_round(self, round_id: int, deadline_at: datetime) -> None:
        if round_id in self._scheduled:
            return
        self._scheduled.add(round_id)
        asyncio.create_task(
            self._wait_and_fire(round_id, deadline_at),
            name=f"timeout_round_{round_id}",
        )
        self.logger.debug(
            f"Scheduled timeout for round {round_id} at {deadline_at}"
        )

    async def _wait_and_fire(
        self, round_id: int, deadline_at: datetime
    ) -> None:
        now = datetime.now(tz=timezone.utc)
        if deadline_at.tzinfo is None:
            deadline_at = deadline_at.replace(tzinfo=timezone.utc)
        delay = (deadline_at - now).total_seconds()

        if delay > 0:
            await asyncio.sleep(delay)

        self._scheduled.discard(round_id)
        await self._handlers.handle_round_timeout(round_id)

    async def _poll_loop(self) -> None:
        while True:
            try:
                await asyncio.sleep(POLL_INTERVAL)
                active = await self.app.store.game.recover_active_games()
                now = datetime.now(tz=timezone.utc)
                for row in active:
                    round_id = row["round_id"]
                    deadline_at = row["deadline_at"]
                    if deadline_at.tzinfo is None:
                        deadline_at = deadline_at.replace(tzinfo=timezone.utc)
                    if round_id not in self._scheduled and deadline_at <= now:
                        self.logger.warning(
                            f"Poll loop found unscheduled overdue round {round_id}, firing",
                        )
                        self._scheduled.add(round_id)
                        asyncio.create_task(
                            self._handlers.handle_round_timeout(round_id),
                            name=f"timeout_recovery_{round_id}",
                        )
            except asyncio.CancelledError:
                raise
            except Exception:
                self.logger.exception("Error in scheduler poll loop")
