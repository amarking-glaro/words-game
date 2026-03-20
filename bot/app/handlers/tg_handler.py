from __future__ import annotations

import time
from logging import getLogger
from typing import TYPE_CHECKING

from app.rabbit.messages import (
    GameCreateCommand,
    GameJoinCommand,
    GameStartCommand,
    GameStopCommand,
    IncomingKey,
    VoteCommand,
    WordSubmitCommand,
)
from app.tg_api.dataclasses import CallbackQuery, Message, UpdateObject

if TYPE_CHECKING:
    from app.context import BotContext


CMD_NEW_GAME = "/new_game"
CMD_STOP_GAME = "/stop_game"
CMD_HELP = "/help"
CMD_START = "/start"


class TGUpdateHandler:
    def __init__(self, ctx: BotContext, mini_app_url: str = "") -> None:
        self.ctx = ctx
        self.mini_app_url = mini_app_url
        self.logger = getLogger(__name__)

    @property
    def tg(self):
        return self.ctx.tg_accessor

    @property
    def pub(self):
        return self.ctx.publisher

    def _mention(self, telegram_id: int) -> str:
        name = self.ctx.users.get(telegram_id, str(telegram_id))
        return f'<a href="tg://user?id={telegram_id}">{name}</a>'

    async def handle(self, update: UpdateObject) -> None:
        try:
            if update.message:
                await self._handle_message(update.message)
            elif update.callback_query:
                await self._handle_callback(update.callback_query)
        except Exception:
            self.logger.exception(
                "Unhandled error in TGUpdateHandler, update_id=%d",
                update.update_id,
            )

    async def _handle_message(self, msg: Message) -> None:
        text = (msg.text or "").strip()
        if not text:
            return

        chat_id = msg.chat.id
        chat_type = msg.chat.type_
        telegram_id = msg.from_.id
        username = msg.from_.username
        firstname = msg.from_.first_name

        self.ctx.users[telegram_id] = f"@{username}" if username else firstname

        if text.startswith(CMD_START):
            await self._cmd_start(chat_id)
            return

        if text.startswith(CMD_NEW_GAME):
            await self._cmd_new_game(
                chat_id, chat_type, telegram_id, username, firstname
            )
            return

        if text.startswith(CMD_STOP_GAME):
            await self._cmd_stop_game(chat_id, chat_type, telegram_id)
            return

        if text.startswith(CMD_HELP):
            await self._cmd_help(chat_id)
            return

        if chat_type in ("group", "supergroup"):
            await self._try_submit_word(chat_id, telegram_id, text)

    async def _cmd_new_game(
        self,
        chat_id: int,
        chat_type: str,
        telegram_id: int,
        username: str | None,
        firstname: str,
    ) -> None:
        if chat_type == "private":
            await self.tg.send_message(
                chat_id, "Игру можно начать только в группе или супергруппе."
            )
            return

        await self.pub.publish(
            IncomingKey.GAME_CREATE,
            GameCreateCommand(
                chat_id=chat_id,
                chat_type=chat_type,
                created_by=telegram_id,
                username=username,
                firstname=firstname,
            ),
        )

    async def _try_submit_word(
        self,
        chat_id: int,
        telegram_id: int,
        word: str,
    ) -> None:
        active = self.ctx.active_rounds.get(chat_id)

        if active is None:
            return

        if active.current_telegram_id != telegram_id:
            await self.tg.send_message(
                chat_id,
                f"Сейчас очередь "
                f"{self._mention(active.current_telegram_id)}, "
                f"подождите своего хода.",
            )
            return

        response_time_ms = int(time.monotonic() * 1000 - active.started_at_ms)

        await self.pub.publish(
            IncomingKey.ROUND_WORD_SUBMIT,
            WordSubmitCommand(
                game_id=active.game_id,
                chat_id=chat_id,
                telegram_id=telegram_id,
                word=word,
                response_time_ms=response_time_ms,
            ),
        )

    async def _cmd_stop_game(
        self, chat_id: int, chat_type: str, telegram_id: int
    ) -> None:
        if chat_type == "private":
            await self.tg.send_message(
                chat_id,
                "Игру можно остановить только в группе или супергруппе.",
            )
            return

        await self.pub.publish(
            IncomingKey.GAME_STOP,
            GameStopCommand(chat_id=chat_id, telegram_id=telegram_id),
        )

    async def _cmd_start(self, chat_id: int) -> None:
        if self.mini_app_url:
            await self.tg.send_message(
                chat_id,
                "👋 Привет! Нажми кнопку, чтобы открыть игру:",
                inline_keyboard=[[
                    {"text": "🎮 Играть", "web_app": {"url": self.mini_app_url}}
                ]],
            )
        else:
            await self._cmd_help(chat_id)

    async def _cmd_help(self, chat_id: int) -> None:
        text = (
            "📖 Правила игры:\n"
            "• /new_game — создать новую игру\n"
            "• /stop_game — досрочно завершить игру (только участник)\n"
            "• Нажми «Присоединиться» чтобы войти в игру\n"
            "• Нажми «Начать», когда все собрались\n"
            "• Отправляй слово на нужную букву в чат\n"
            "• Голосуй за слова других кнопками под сообщением\n"
            "• Не успел или слово отклонено — выбываешь\n"
            "• Последний оставшийся побеждает 🏆"
        )
        await self.tg.send_message(chat_id, text)

    async def _handle_callback(self, cb: CallbackQuery) -> None:
        data = cb.data or ""
        telegram_id = cb.from_.id
        username = cb.from_.username
        firstname = cb.from_.first_name
        chat_id = cb.message.chat.id if cb.message else 0

        self.ctx.users[telegram_id] = f"@{username}" if username else firstname

        parts = data.split(":")

        try:
            action = parts[0]

            if action == "join" and len(parts) >= 2:
                await self._cb_join(
                    cb.callback_id,
                    chat_id,
                    int(parts[1]),
                    telegram_id,
                    username,
                    firstname,
                )
            elif action == "start" and len(parts) >= 2:
                await self._cb_start(
                    cb.callback_id, chat_id, int(parts[1]), telegram_id
                )
            elif action == "vote" and len(parts) >= 4:
                await self._cb_vote(
                    cb.callback_id,
                    chat_id,
                    game_id=int(parts[1]),
                    word_id=int(parts[2]),
                    telegram_id=telegram_id,
                    vote=parts[3] == "yes",
                )
            else:
                self.logger.warning("Unknown callback data: '%s'", data)
                await self.tg.answer_callback_query(
                    cb.callback_id, "Неизвестное действие"
                )

        except (IndexError, ValueError):
            self.logger.warning("Malformed callback data: '%s'", data)
            await self.tg.answer_callback_query(cb.callback_id, "Ошибка данных")

    async def _cb_join(
        self,
        callback_id: int,
        chat_id: int,
        game_id: int,
        telegram_id: int,
        username: str | None,
        firstname: str,
    ) -> None:
        await self.pub.publish(
            IncomingKey.GAME_JOIN,
            GameJoinCommand(
                game_id=game_id,
                chat_id=chat_id,
                telegram_id=telegram_id,
                username=username,
                firstname=firstname,
            ),
        )
        await self.tg.answer_callback_query(
            callback_id, "Вы присоединились к игре!"
        )

    async def _cb_start(
        self,
        callback_id: int,
        chat_id: int,
        game_id: int,
        telegram_id: int,
    ) -> None:
        await self.pub.publish(
            IncomingKey.GAME_START,
            GameStartCommand(
                game_id=game_id,
                chat_id=chat_id,
                telegram_id=telegram_id,
            ),
        )
        await self.tg.answer_callback_query(callback_id, "")

    async def _cb_vote(
        self,
        callback_id: int,
        chat_id: int,
        game_id: int,
        word_id: int,
        telegram_id: int,
        vote: bool,
    ) -> None:
        if self.ctx.active_word_authors.get(chat_id) == telegram_id:
            await self.tg.answer_callback_query(
                callback_id, "Нельзя голосовать за своё слово"
            )
            return

        await self.pub.publish(
            IncomingKey.ROUND_VOTE,
            VoteCommand(
                game_id=game_id,
                chat_id=chat_id,
                word_id=word_id,
                telegram_id=telegram_id,
                vote=vote,
            ),
        )
        await self.tg.answer_callback_query(callback_id, "Голос отправлен")
