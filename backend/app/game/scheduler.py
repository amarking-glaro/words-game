from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from logging import getLogger
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.web.app import Application

POLL_INTERVAL = 10


class RoundScheduler:
    def __init__(self, app: Application) -> None:
        self.app = app
        self.logger = getLogger(__name__)
        self._tasks: dict[int, asyncio.Task] = {}  # round_id : Task
        self._lobby_tasks: dict[int, asyncio.Task] = {}  # game_id : Task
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
        active = await self.app.store.game.recover_active_games()  # type: ignore[union-attr]
        for row in active:
            self._schedule_round(row["round_id"], row["deadline_at"])
        self.logger.info(
            "RoundScheduler recovered %d active round(s)",
            len(active)
        )

    def schedule(self, round_id: int, deadline_at: datetime) -> None:
        self._schedule_round(round_id, deadline_at)

    def schedule_lobby(self, game_id: int, deadline_at: datetime) -> None:
        if game_id in self._lobby_tasks:
            return
        task = asyncio.create_task(
            self._wait_lobby(game_id, deadline_at),
            name=f"lobby_timeout_{game_id}",
        )
        self._lobby_tasks[game_id] = task
        self.logger.debug(
            "Scheduled lobby timeout for game %d at %s",
            game_id,
            deadline_at.isoformat(),
        )

    def cancel_lobby(self, game_id: int) -> None:
        task = self._lobby_tasks.pop(game_id, None)
        if task:
            task.cancel()
            self.logger.debug("Cancelled lobby timer for game %d", game_id)

    async def _wait_lobby(self, game_id: int, deadline_at: datetime) -> None:
        now = datetime.now(tz=timezone.utc)
        if deadline_at.tzinfo is None:
            deadline_at = deadline_at.replace(tzinfo=timezone.utc)
        delay = (deadline_at - now).total_seconds()
        if delay > 0:
            try:
                await asyncio.sleep(delay)
            except asyncio.CancelledError:
                return
        self._lobby_tasks.pop(game_id, None)
        await self._handlers.handle_lobby_timeout(game_id)

    def cancel(self, round_id: int) -> None:
        """Отменяет таймер раунда (например, при принудительной остановке игры)"""
        task = self._tasks.pop(round_id, None)
        if task:
            task.cancel()
            self.logger.debug("Cancelled timer for round %d", round_id)

    def reschedule(self, round_id: int, new_deadline: datetime) -> None:
        """Отменяет существующий таймер и выставляет новый с новым дедлайном"""
        existing = self._tasks.pop(round_id, None)
        if existing:
            existing.cancel()
            self.logger.debug(
                "Cancelled old timer for round %d, rescheduling",
                round_id
            )
        self._schedule_round(round_id, new_deadline)

    def _schedule_round(self, round_id: int, deadline_at: datetime) -> None:
        if round_id in self._tasks:
            return
        task = asyncio.create_task(
            self._wait_and_fire(round_id, deadline_at),
            name=f"timeout_round_{round_id}",
        )
        self._tasks[round_id] = task
        self.logger.debug(
            "Scheduled timeout for round %d at %s", 
            round_id,
            deadline_at.isoformat()
        )


    async def _wait_and_fire(
        self, round_id: int, deadline_at: datetime
    ) -> None:
        now = datetime.now(tz=timezone.utc)
        if deadline_at.tzinfo is None:
            deadline_at = deadline_at.replace(tzinfo=timezone.utc)
        delay = (deadline_at - now).total_seconds()

        if delay > 0:
            try:
                await asyncio.sleep(delay)
            except asyncio.CancelledError:
                # reschedule() отменил задачу - выход без срабатывания
                return

        self._tasks.pop(round_id, None)
        await self._handlers.handle_round_timeout(round_id)

    async def _poll_loop(self) -> None:
        while True:
            try:
                await asyncio.sleep(POLL_INTERVAL)
                active = await self.app.store.game.recover_active_games()  # type: ignore[union-attr]
                now = datetime.now(tz=timezone.utc)
                for row in active:
                    round_id = row["round_id"]
                    deadline_at = row["deadline_at"]
                    if deadline_at.tzinfo is None:
                        deadline_at = deadline_at.replace(tzinfo=timezone.utc)
                    if round_id not in self._tasks and deadline_at <= now:
                        self.logger.warning(
                            "Poll loop found unscheduled overdue round %d, firing",
                            round_id
                        )
                        self._tasks[round_id] = asyncio.create_task(
                            self._handlers.handle_round_timeout(round_id),
                            name=f"timeout_recovery_{round_id}",
                        )
            except asyncio.CancelledError:
                raise
            except Exception:
                self.logger.exception("Error in scheduler poll loop")
