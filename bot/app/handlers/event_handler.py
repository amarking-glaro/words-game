from __future__ import annotations

import time
from datetime import datetime, timezone
from logging import getLogger
from typing import TYPE_CHECKING

from app.context import ActiveRound
from app.rabbit.messages import (
    DuelInviteFailedEvent,
    DuelInviteSentEvent,
    ErrorEvent,
    GameCancelledEvent,
    GameFinishedEvent,
    GameStartedEvent,
    GameStoppedEvent,
    OutgoingKey,
    PlayerJoinedEvent,
    RoundResultEvent,
    RoundStartedEvent,
    WordSubmitResultEvent,
)

if TYPE_CHECKING:
    from app.context import BotContext


class BackendEventHandler:
    def __init__(self, ctx: BotContext) -> None:
        self.ctx = ctx
        self.logger = getLogger(__name__)

    @property
    def tg(self):
        return self.ctx.tg_accessor

    async def handle(self, routing_key: str, event: object) -> None:
        try:
            if routing_key == OutgoingKey.GAME_STARTED:
                await self._on_game_started(event)
            elif routing_key == OutgoingKey.ROUND_STARTED:
                await self._on_round_started(event)
            elif routing_key == OutgoingKey.WORD_SUBMIT_RESULT:
                await self._on_word_submit_result(event)
            elif routing_key == OutgoingKey.ROUND_RESULT:
                await self._on_round_result(event)
            elif routing_key == OutgoingKey.PLAYER_JOINED:
                await self._on_player_joined(event)
            elif routing_key == OutgoingKey.GAME_FINISHED:
                await self._on_game_finished(event)
            elif routing_key == OutgoingKey.GAME_STOPPED:
                await self._on_game_stopped(event)
            elif routing_key == OutgoingKey.GAME_CANCELLED:
                await self._on_game_cancelled(event)
            elif routing_key == OutgoingKey.ERROR:
                await self._on_error(event)
            elif routing_key == OutgoingKey.DUEL_INVITE_SENT:
                await self._on_duel_invite_sent(event)
            elif routing_key == OutgoingKey.DUEL_INVITE_FAILED:
                await self._on_duel_invite_failed(event)
            else:
                self.logger.warning(
                    "No handler for routing_key='%s'", routing_key
                )
        except Exception:
            self.logger.exception(
                "Error handling backend event key='%s'", routing_key
            )

    async def _on_game_started(self, event: GameStartedEvent) -> None:
        if len(event.player_ids) == 1:
            keyboard = [
                [
                    {
                        "text": "Присоединиться",
                        "callback_data": f"join:{event.game_id}",
                    },
                    {
                        "text": "Начать игру",
                        "callback_data": f"start:{event.game_id}",
                    },
                ]
            ]
            await self.tg.send_message(
                event.chat_id,
                "🎮 Новая игра создана! Нажмите "
                "«Присоединиться», затем «Начать игру».",
                inline_keyboard=keyboard,
            )
        else:
            count = len(event.player_ids)
            await self.tg.send_message(
                event.chat_id,
                f"🚀 Игра началась! Участников: {count}. Первый ход — сейчас!",
            )

    async def _on_player_joined(self, event: PlayerJoinedEvent) -> None:
        self.ctx.users[event.telegram_id] = event.firstname
        await self.tg.send_message(
            event.chat_id,
            f"✅ {event.firstname} присоединился к игре!",
        )

    async def _on_round_started(self, event: RoundStartedEvent) -> None:
        self.ctx.active_rounds[event.chat_id] = ActiveRound(
            game_id=event.game_id,
            round_id=event.round_id,
            current_telegram_id=event.current_telegram_id,
            started_at_ms=time.monotonic() * 1000,
        )

        if event.last_word:
            i = 1
            required = event.last_word[-i].lower()
            while required in ("ъ", "ы", "ь"):
                i += 1
                if i >= len(event.last_word):
                    required = "Любая"
                    break
                required = event.last_word[-i].lower()
            text = (
                f"➡️ Ход игрока {self._mention(event.current_telegram_id)}\n"
                f"Последнее принятое слово: «{event.last_word}»\n"
                f"Нужна буква: «{required}»\n"
                f"⏱ Время на ответ: {self._format_deadline(event.deadline_at)}"
            )
        else:
            text = (
                f"➡️ Первый ход: {self._mention(event.current_telegram_id)}\n"
                f"Напишите любое слово!\n"
                f"⏱ Время на ответ: {self._format_deadline(event.deadline_at)}"
            )
        await self.tg.send_message(event.chat_id, text)

    async def _on_word_submit_result(
        self, event: WordSubmitResultEvent
    ) -> None:
        self.ctx.active_rounds.pop(event.chat_id, None)
        self.ctx.active_word_authors[event.chat_id] = event.author_telegram_id

        keyboard = [
            [
                {
                    "text": "✅ Да, такое слово есть",
                    "callback_data": f"vote:{event.game_id}:"
                    f"{event.word_id}:yes",
                },
                {
                    "text": "❌ Нет, не существует",
                    "callback_data": f"vote:{event.game_id}:{event.word_id}:no",
                },
            ]
        ]
        text = (
            f"📝 {self._mention(event.author_telegram_id)} предлагает слово: "
            f"«{event.word}»\n"
            f"⏱ Голосование продлится: "
            f"{self._format_deadline(event.vote_deadline_at)}\n"
            f"Существует ли такое слово?"
        )
        await self.tg.send_message(
            event.chat_id,
            text,
            inline_keyboard=keyboard,
        )

    async def _on_round_result(self, event: RoundResultEvent) -> None:
        lines: list[str] = []

        if event.accepted is None:
            lines.append(
                f"⏰ Игрок {self._mention(event.eliminated_telegram_id)} "
                f"не успел предложить слово и выбывает!"
            )
        elif event.accepted:
            lines.append(
                f"✅ Слово «{event.word}» принято! "
                f"({event.yes_count} за / {event.no_count} против)"
            )
        else:
            lines.append(
                f"❌ Слово «{event.word}» отклонено. "
                f"({event.yes_count} за / {event.no_count} против)\n"
                f"Игрок {self._mention(event.eliminated_telegram_id)} выбывает!"
            )

        self.ctx.active_word_authors.pop(event.chat_id, None)
        if event.game_finished:
            lines.append("")
            lines.append(
                f"🏆 Игра завершена! Победитель: "
                f"{self._mention(event.winner_telegram_id)}"
            )
            self.ctx.active_rounds.pop(event.chat_id, None)
            self._cleanup_users(event.leaderboard)
        else:
            lines.append(
                f"➡️ Следующий ход: {self._mention(event.next_telegram_id)}"
            )

        await self.tg.send_message(event.chat_id, "\n".join(lines))

        if event.game_finished:
            await self.tg.send_message(
                event.chat_id,
                self._format_leaderboard(event.leaderboard),
            )

    def _cleanup_users(self, leaderboard: list[dict]) -> None:
        for row in leaderboard:
            self.ctx.users.pop(row.get("telegram_id"), None)

    async def _on_game_finished(self, event: GameFinishedEvent) -> None:
        self.ctx.active_rounds.pop(event.chat_id, None)
        self._cleanup_users(event.leaderboard)
        await self.tg.send_message(
            event.chat_id,
            f"🏆 Игра завершена! Победитель: "
            f"{self._mention(event.winner_telegram_id)}",
        )
        await self.tg.send_message(
            event.chat_id,
            self._format_leaderboard(event.leaderboard),
        )

    async def _on_game_stopped(self, event: GameStoppedEvent) -> None:
        self.ctx.active_rounds.pop(event.chat_id, None)
        self.ctx.active_word_authors.pop(event.chat_id, None)
        await self.tg.send_message(
            event.chat_id,
            f"🛑 Игра остановлена игроком "
            f"{self._mention(event.stopped_by_telegram_id)}.",
        )

    async def _on_game_cancelled(self, event: GameCancelledEvent) -> None:
        self.ctx.active_rounds.pop(event.chat_id, None)
        self.ctx.active_word_authors.pop(event.chat_id, None)
        await self.tg.send_message(
            event.chat_id,
            "❌ Игра отменена: недостаточно игроков для старта.",
        )

    async def _on_error(self, event: ErrorEvent) -> None:
        messages = {
            "game_already_exists": "В этом чате уже есть активная игра.",
            "game_not_found": "Игра не найдена.",
            "game_not_waiting": "Игра уже началась, присоединиться нельзя.",
            "game_already_started": "Игра уже запущена.",
            "game_already_finished": "Эта игра уже завершена.",
            "not_enough_players": "Недостаточно игроков для старта "
            "(минимум 2).",
            "already_in_game": "Вы уже участвуете в этой игре.",
            "not_your_turn": "Сейчас не ваш ход.",
            "wrong_round_status": "Сейчас нельзя выполнить это действие.",
            "already_voted": "Вы уже проголосовали за это слово.",
            "player_not_found": "Вы не участвуете в этой игре.",
        }

        if event.error_code == "invalid_word":
            msg = event.error_message
            if "already used" in msg:
                parts = msg.split("'")
                word = parts[1] if len(parts) > 1 else ""
                text = f"Слово «{word}» уже использовалось в этой игре."
            else:
                parts = msg.split("'")
                expected = parts[1] if len(parts) > 1 else "?"
                text = f"Слово должно начинаться на «{expected.upper()}»."
        else:
            text = messages.get(
                event.error_code, f"Ошибка: {event.error_message}"
            )

        if event.telegram_id:
            text = (
                f"{self._mention(event.telegram_id)}, "
                f"{text[0].lower()}{text[1:]}"
            )

        await self.tg.send_message(event.chat_id, text)

    async def _on_duel_invite_sent(self, event: DuelInviteSentEvent) -> None:
        keyboard = [
            [
                {
                    "text": "✅ Принять вызов",
                    "callback_data": f"duel_accept:{event.token}",
                },
            ]
        ]
        text = (
            f"⚔️ {event.inviter_firstname} вызывает вас на дуэль в игру слов!\n"
            f"Нажмите кнопку ниже, чтобы принять."
        )
        await self.tg.send_message(
            event.invitee_personal_chat_id,
            text,
            inline_keyboard=keyboard,
        )

    async def _on_duel_invite_failed(self, event: DuelInviteFailedEvent) -> None:
        await self.tg.send_message(
            event.inviter_chat_id,
            "❌ Не удалось отправить приглашение: игрок ещё не запустил бота.",
        )

    def _mention(self, telegram_id: int) -> str:
        name = self.ctx.users.get(telegram_id, str(telegram_id))
        return f'<a href="tg://user?id={telegram_id}">{name}</a>'

    @staticmethod
    def _format_deadline(deadline_iso: str) -> str:
        try:
            deadline = datetime.fromisoformat(deadline_iso)
            now = datetime.now(tz=timezone.utc)
            seconds = max(0, int((deadline - now).total_seconds()))
            return f"{seconds} сек"
        except (ValueError, AttributeError):
            return deadline_iso

    @staticmethod
    def _format_leaderboard(leaderboard: list[dict]) -> str:
        if not leaderboard:
            return "Таблица результатов пуста."

        medals = ["🥇", "🥈", "🥉"]
        lines = ["📊 Итоговая таблица:\n"]
        for i, row in enumerate(leaderboard):
            medal = medals[i] if i < len(medals) else f"{i + 1}."
            name = row.get("firstname", "Игрок")
            words = row.get("word_count", 0)
            best_ms = row.get("best_time_ms")
            best_time = f"{best_ms / 1000:.1f}с" if best_ms else "—"
            lines.append(
                f"{medal} {name} — слов: {words}, лучшее время: {best_time}"
            )
        return "\n".join(lines)
