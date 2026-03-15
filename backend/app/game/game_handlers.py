from __future__ import annotations

from datetime import timedelta, timezone
from datetime import datetime as dt
from logging import getLogger
from typing import TYPE_CHECKING

from app.store.game.accessor import (
    AlreadyVotedError,
    GameAlreadyExistsError,
    GameAlreadyFinishedError,
    GameNotFoundError,
    GameNotWaitingError,
    InvalidWordError,
    NotEnoughPlayersError,
    NotYourTurnError,
    PlayerAlreadyInGameError,
    PlayerNotFoundError,
    WrongRoundStatusError,
)
from app.store.rabbit.messages import (
    ErrorEvent,
    GameCancelledEvent,
    GameCreateCommand,
    GameJoinCommand,
    GameStartCommand,
    GameStartedEvent,
    GameStopCommand,
    GameStoppedEvent,
    IncomingKey,
    OutgoingKey,
    PlayerJoinedEvent,
    RoundResultEvent,
    RoundStartedEvent,
    VoteCommand,
    WordSubmitCommand,
    WordSubmitResultEvent,
)

if TYPE_CHECKING:
    from app.web.app import Application


class GameHandlers:
    def __init__(self, app: Application) -> None:
        self.app = app
        self.logger = getLogger(__name__)

    @property
    def scheduler(self):
        return self.app.scheduler

    @property
    def rabbit(self):
        return self.app.store.rabbit  # type: ignore[union-attr]

    @property
    def game(self):
        return self.app.store.game  # type: ignore[union-attr]

    async def handle_game_create(self, cmd: GameCreateCommand) -> None:
        self.logger.info(
            "handle_game_create: chat_id=%d, created_by=%d",
            cmd.chat_id,
            cmd.created_by,
        )
        try:
            game_id, telegram_id = await self.game.create_game(
                chat_id=cmd.chat_id,
                chat_type=cmd.chat_type,
                telegram_id=cmd.created_by,
                username=cmd.username,
                firstname=cmd.firstname,
            )
            await self.rabbit.publish(
                OutgoingKey.GAME_STARTED,
                GameStartedEvent(
                    game_id=game_id,
                    chat_id=cmd.chat_id,
                    player_ids=[telegram_id],
                ),
            )
            lobby_deadline = (
                dt.now(tz=timezone.utc) + timedelta(seconds=30)
            )
            self.scheduler.schedule_lobby(game_id, lobby_deadline)

        except GameAlreadyExistsError as e:
            await self._publish_error(
                chat_id=cmd.chat_id,
                telegram_id=cmd.created_by,
                original_key=IncomingKey.GAME_CREATE.value,
                error_code="game_already_exists",
                error_message=str(e),
            )

    async def handle_game_join(self, cmd: GameJoinCommand) -> None:
        self.logger.info(
            "handle_game_join: game_id=%d, telegram_id=%d",
            cmd.game_id,
            cmd.telegram_id
        )
        try:
            await self.game.join_game(
                game_id=cmd.game_id,
                chat_id=cmd.chat_id,
                telegram_id=cmd.telegram_id,
                username=cmd.username,
                firstname=cmd.firstname,
            )
            await self.rabbit.publish(
                OutgoingKey.PLAYER_JOINED,
                PlayerJoinedEvent(
                    game_id=cmd.game_id,
                    chat_id=cmd.chat_id,
                    telegram_id=cmd.telegram_id,
                    firstname=cmd.firstname,
                ),
            )

        except GameNotFoundError as e:
            await self._publish_error(
                chat_id=cmd.chat_id,
                telegram_id=cmd.telegram_id,
                original_key=IncomingKey.GAME_JOIN.value,
                error_code="game_not_found",
                error_message=str(e),
            )
        except GameNotWaitingError as e:
            await self._publish_error(
                chat_id=cmd.chat_id,
                telegram_id=cmd.telegram_id,
                original_key=IncomingKey.GAME_JOIN.value,
                error_code="game_not_waiting",
                error_message=str(e),
            )
        except PlayerAlreadyInGameError as e:
            await self._publish_error(
                chat_id=cmd.chat_id,
                telegram_id=cmd.telegram_id,
                original_key=IncomingKey.GAME_JOIN.value,
                error_code="already_in_game",
                error_message=str(e),
            )

    async def handle_game_start(self, cmd: GameStartCommand) -> None:
        self.logger.info(
            "handle_game_start: game_id=%d, by=%d",
            cmd.game_id,
            cmd.telegram_id
        )
        try:
            result = await self.game.start_game(
                game_id=cmd.game_id,
                telegram_id=cmd.telegram_id,
            )
            await self.rabbit.publish(
                OutgoingKey.GAME_STARTED,
                GameStartedEvent(
                    game_id=result.game_id,
                    chat_id=result.chat_id,
                    player_ids=result.player_ids,
                ),
            )
            await self.rabbit.publish(
                OutgoingKey.ROUND_STARTED,
                RoundStartedEvent(
                    game_id=result.game_id,
                    chat_id=result.chat_id,
                    round_id=result.first_round_id,
                    current_telegram_id=result.first_telegram_id,
                    last_word=None,
                    deadline_at=result.deadline_at.isoformat(),
                ),
            )
            self.scheduler.cancel_lobby(cmd.game_id)
            self.scheduler.schedule(result.first_round_id, result.deadline_at)

        except GameNotFoundError as e:
            await self._publish_error(
                chat_id=cmd.chat_id,
                telegram_id=cmd.telegram_id,
                original_key=IncomingKey.GAME_START.value,
                error_code="game_not_found",
                error_message=str(e),
            )
        except GameAlreadyFinishedError as e:
            await self._publish_error(
                chat_id=cmd.chat_id,
                telegram_id=cmd.telegram_id,
                original_key=IncomingKey.GAME_START.value,
                error_code="game_already_finished",
                error_message=str(e),
            )
        except GameNotWaitingError as e:
            await self._publish_error(
                chat_id=cmd.chat_id,
                telegram_id=cmd.telegram_id,
                original_key=IncomingKey.GAME_START.value,
                error_code="game_already_started",
                error_message=str(e),
            )
        except NotEnoughPlayersError as e:
            await self._publish_error(
                chat_id=cmd.chat_id,
                telegram_id=cmd.telegram_id,
                original_key=IncomingKey.GAME_START.value,
                error_code="not_enough_players",
                error_message=str(e),
            )
        except PlayerNotFoundError as e:
            await self._publish_error(
                chat_id=cmd.chat_id,
                telegram_id=cmd.telegram_id,
                original_key=IncomingKey.GAME_START.value,
                error_code="player_not_found",
                error_message=str(e),
            )

    async def handle_game_stop(self, cmd: GameStopCommand) -> None:
        self.logger.info(
            "handle_game_stop: chat_id=%d, by=%d",
            cmd.chat_id,
            cmd.telegram_id,
        )
        try:
            game_id, round_id = await self.game.stop_game(
                chat_id=cmd.chat_id,
                telegram_id=cmd.telegram_id,
            )
            if round_id is not None:
                self.scheduler.cancel(round_id)
            self.scheduler.cancel_lobby(game_id)
            await self.rabbit.publish(
                OutgoingKey.GAME_STOPPED,
                GameStoppedEvent(
                    game_id=game_id,
                    chat_id=cmd.chat_id,
                    stopped_by_telegram_id=cmd.telegram_id,
                ),
            )
        except GameNotFoundError as e:
            await self._publish_error(
                chat_id=cmd.chat_id,
                telegram_id=cmd.telegram_id,
                original_key=IncomingKey.GAME_STOP.value,
                error_code="game_not_found",
                error_message=str(e),
            )
        except PlayerNotFoundError as e:
            await self._publish_error(
                chat_id=cmd.chat_id,
                telegram_id=cmd.telegram_id,
                original_key=IncomingKey.GAME_STOP.value,
                error_code="player_not_found",
                error_message=str(e),
            )

    async def handle_word_submit(self, cmd: WordSubmitCommand) -> None:
        self.logger.info(
            "handle_word_submit: game_id=%d, telegram_id=%d, word='%s'",
            cmd.game_id,
            cmd.telegram_id,
            cmd.word
        )
        try:
            result = await self.game.submit_word(
                game_id=cmd.game_id,
                telegram_id=cmd.telegram_id,
                word=cmd.word,
                response_time_ms=cmd.response_time_ms,
            )

            await self.rabbit.publish(
                OutgoingKey.WORD_SUBMIT_RESULT,
                WordSubmitResultEvent(
                    game_id=cmd.game_id,
                    chat_id=result.chat_id,
                    round_id=result.round_id,
                    word_id=result.word_id,
                    word=result.word,
                    author_telegram_id=cmd.telegram_id,
                    vote_deadline_at=result.vote_deadline_at.isoformat(),
                ),
            )
            # переставляем таймер: теперь ждём истечения vote_deadline
            self.scheduler.reschedule(result.round_id, result.vote_deadline_at)

        except NotYourTurnError as e:
            await self._publish_error(
                chat_id=cmd.chat_id,
                telegram_id=cmd.telegram_id,
                original_key=IncomingKey.ROUND_WORD_SUBMIT.value,
                error_code="not_your_turn",
                error_message=str(e),
            )
        except WrongRoundStatusError as e:
            await self._publish_error(
                chat_id=cmd.chat_id,
                telegram_id=cmd.telegram_id,
                original_key=IncomingKey.ROUND_WORD_SUBMIT.value,
                error_code="wrong_round_status",
                error_message=str(e),
            )
        except InvalidWordError as e:
            await self._publish_error(
                chat_id=cmd.chat_id,
                telegram_id=cmd.telegram_id,
                original_key=IncomingKey.ROUND_WORD_SUBMIT.value,
                error_code="invalid_word",
                error_message=str(e),
            )
        except PlayerNotFoundError as e:
            await self._publish_error(
                chat_id=cmd.chat_id,
                telegram_id=cmd.telegram_id,
                original_key=IncomingKey.ROUND_WORD_SUBMIT.value,
                error_code="player_not_found",
                error_message=str(e),
            )

    async def handle_vote(self, cmd: VoteCommand) -> None:
        self.logger.info(
            "handle_vote: game_id=%d, word_id=%d, telegram_id=%d, vote=%d",
            cmd.game_id,
            cmd.word_id,
            cmd.telegram_id,
            cmd.vote
        )
        try:
            result = await self.game.submit_vote(
                game_id=cmd.game_id,
                word_id=cmd.word_id,
                telegram_id=cmd.telegram_id,
                vote=cmd.vote,
            )

            if not result.voting_closed:
                return

            await self.rabbit.publish(
                OutgoingKey.ROUND_RESULT,
                RoundResultEvent(
                    game_id=cmd.game_id,
                    chat_id=result.chat_id,
                    round_id=result.round_id,
                    word_id=result.word_id,
                    word=result.word,
                    accepted=result.accepted,
                    yes_count=result.yes_count,
                    no_count=result.no_count,
                    eliminated_telegram_id=result.eliminated_telegram_id,
                    reason=result.reason,
                    round_number=result.round_number,
                    game_finished=result.game_finished,
                    next_round_id=result.next_round_id,
                    next_telegram_id=result.next_telegram_id,
                    next_deadline_at=(
                        result.next_deadline_at.isoformat()
                        if result.next_deadline_at
                        else None
                    ),
                    winner_telegram_id=result.winner_telegram_id,
                    leaderboard=result.leaderboard,
                ),
            )
            if result.next_round_id and result.next_deadline_at:
                await self.rabbit.publish(
                    OutgoingKey.ROUND_STARTED,
                    RoundStartedEvent(
                        game_id=cmd.game_id,
                        chat_id=result.chat_id,
                        round_id=result.next_round_id,
                        current_telegram_id=result.next_telegram_id,
                        last_word=result.last_word,
                        deadline_at=result.next_deadline_at.isoformat(),
                    ),
                )
                self.scheduler.schedule(
                    result.next_round_id, result.next_deadline_at
                )

        except AlreadyVotedError as e:
            await self._publish_error(
                chat_id=cmd.chat_id,
                telegram_id=cmd.telegram_id,
                original_key=IncomingKey.ROUND_VOTE.value,
                error_code="already_voted",
                error_message=str(e),
            )
        except WrongRoundStatusError as e:
            await self._publish_error(
                chat_id=cmd.chat_id,
                telegram_id=cmd.telegram_id,
                original_key=IncomingKey.ROUND_VOTE.value,
                error_code="wrong_round_status",
                error_message=str(e),
            )
        except PlayerNotFoundError as e:
            await self._publish_error(
                chat_id=cmd.chat_id,
                telegram_id=cmd.telegram_id,
                original_key=IncomingKey.ROUND_VOTE.value,
                error_code="player_not_found",
                error_message=str(e),
            )

    async def handle_lobby_timeout(self, game_id: int) -> None:
        self.logger.info("handle_lobby_timeout: game_id=%d", game_id)
        result = await self.game.handle_lobby_timeout(game_id)

        if result is None:
            # игра уже не в waiting — запущена или остановлена вручную
            return

        if not result.started:
            # недостаточно игроков — игра отменена
            await self.rabbit.publish(
                OutgoingKey.GAME_CANCELLED,
                GameCancelledEvent(
                    game_id=result.game_id,
                    chat_id=result.chat_id,
                    reason="not_enough_players",
                ),
            )
            return

        # достаточно игроков — игра автозапущена
        await self.rabbit.publish(
            OutgoingKey.GAME_STARTED,
            GameStartedEvent(
                game_id=result.game_id,
                chat_id=result.chat_id,
                player_ids=result.player_ids,
            ),
        )
        await self.rabbit.publish(
            OutgoingKey.ROUND_STARTED,
            RoundStartedEvent(
                game_id=result.game_id,
                chat_id=result.chat_id,
                round_id=result.first_round_id,
                current_telegram_id=result.first_telegram_id,
                last_word=None,
                deadline_at=result.deadline_at.isoformat(),
            ),
        )
        self.scheduler.schedule(result.first_round_id, result.deadline_at)

    async def handle_round_timeout(self, round_id: int) -> None:
        self.logger.info(
            "handle_round_timeout: round_id=%d",
            round_id
        )
        try:
            result = await self.game.handle_round_timeout(round_id)

            if result is None:
                return

            # accepted is None - таймаут без слова (waiting_word)
            # accepted is True/False - голосование истекло, результат по частичным голосам
            reason = "timeout" if result.accepted is None else "vote_timeout"

            await self.rabbit.publish(
                OutgoingKey.ROUND_RESULT,
                RoundResultEvent(
                    game_id=result.game_id,
                    chat_id=result.chat_id,
                    round_id=result.round_id,
                    word_id=result.word_id,
                    word=result.word,
                    accepted=result.accepted,
                    yes_count=result.yes_count,
                    no_count=result.no_count,
                    eliminated_telegram_id=result.eliminated_telegram_id,
                    reason=reason,
                    round_number=result.round_number,
                    game_finished=result.game_finished,
                    next_round_id=result.next_round_id,
                    next_telegram_id=result.next_telegram_id,
                    next_deadline_at=(
                        result.next_deadline_at.isoformat()
                        if result.next_deadline_at
                        else None
                    ),
                    winner_telegram_id=result.winner_telegram_id,
                    leaderboard=result.leaderboard,
                ),
            )
            if result.next_round_id and result.next_deadline_at:
                await self.rabbit.publish(
                    OutgoingKey.ROUND_STARTED,
                    RoundStartedEvent(
                        game_id=result.game_id,
                        chat_id=result.chat_id,
                        round_id=result.next_round_id,
                        current_telegram_id=result.next_telegram_id,
                        last_word=result.last_word,
                        deadline_at=result.next_deadline_at.isoformat(),
                    ),
                )
                self.scheduler.schedule(
                    result.next_round_id, result.next_deadline_at
                )

        except GameNotFoundError:
            self.logger.warning(
                "handle_round_timeout: round %d not found, skipping",
                round_id
            )

    async def _publish_error(
        self,
        chat_id: int,
        telegram_id: int | None,
        original_key: str,
        error_code: str,
        error_message: str,
    ) -> None:
        await self.rabbit.publish(
            OutgoingKey.ERROR,
            ErrorEvent(
                chat_id=chat_id,
                telegram_id=telegram_id,
                original_key=original_key,
                error_code=error_code,
                error_message=error_message,
            ),
        )
