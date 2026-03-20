from __future__ import annotations

from datetime import datetime as dt, timedelta, timezone

from aiohttp_apispec import request_schema

from app.game_web.schemes import (
    DuelInviteRequestSchema,
    DuelInviteResponseSchema,
    GameCreateRequestSchema,
    GameCreateResponseSchema,
    GameJoinRequestSchema,
    GameJoinResponseSchema,
    GameStartResponseSchema,
    GameStopResponseSchema,
    LeaderboardEntrySchema,
    RuleUpdateRequestSchema,
    SoloWordSubmitResponseSchema,
    VoteRequestSchema,
    VoteResponseSchema,
    WordSubmitInvalidResponseSchema,
    WordSubmitRequestSchema,
    WordSubmitResponseSchema,
)
from app.store.game.dataclasses import (
    AlreadyVotedError,
    DictionaryCheckError,
    DuelInviteExpiredError,
    DuelInviteNotFoundError,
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
    DuelInviteFailedEvent,
    DuelInviteSentEvent,
    GameStartedEvent,
    GameStoppedEvent,
    OutgoingKey,
    PlayerJoinedEvent,
    RoundResultEvent,
    RoundStartedEvent,
    WordSubmitResultEvent,
)
from app.web.utils import error_json_response, json_response
from app.web.mixins import GameWebView


class GameCollectionView(GameWebView):
    """GET /game_web/games - список игр;
    POST - создать игру"""
    async def get(self):
        q = self.request.rel_url.query
        raw_status = q.get("status")
        raw_chat_id = q.get("chat_id")
        page = max(1, int(q.get("page", "1")))
        page_size = min(100, max(1, int(q.get("page_size", "20"))))

        chat_id = int(raw_chat_id) if raw_chat_id else None

        if raw_status is not None:
            valid = {"waiting", "answering", "voting", "paused", "finished"}
            if raw_status not in valid:
                return error_json_response(
                    http_status=400,
                    status="bad_request",
                    message=f"Invalid status '{raw_status}'. Valid: {sorted(valid)}",
                )

        games, total = await self.store.game.list_games(
            status=raw_status,
            chat_id=chat_id,
            page=page,
            page_size=page_size,
        )
        return json_response(
            data={
                "games": games,
                "total": total,
                "page": page,
                "page_size": page_size,
            }
        )

    @request_schema(GameCreateRequestSchema)
    async def post(self):
        d = self.data
        mode = d.get("mode", "group")
        language = d.get("language", "ru")
        time_decrement = d.get("time_decrement", 0)

        try:
            game_id, telegram_id = await self.store.game.create_game(
                chat_id=d["chat_id"],
                chat_type=d["chat_type"],
                telegram_id=self.tg_user["tg_id"],
                username=self.tg_user.get("username"),
                firstname=self.tg_user["first_name"],
                mode=mode,
                language=language,
                time_decrement=time_decrement,
            )
        except GameAlreadyExistsError as e:
            return error_json_response(
                http_status=409, status="conflict", message=str(e)
            )

        # solo: сразу начинаем без ожидания
        if mode == "solo":
            try:
                result = await self.store.game.start_game(
                    game_id=game_id,
                    telegram_id=telegram_id,
                )
            except Exception as e:
                return error_json_response(
                    http_status=500, status="internal_error", message=str(e)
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
            self.scheduler.schedule(result.first_round_id, result.deadline_at)

            # Если первый ход у системного игрока — ходим сразу
            if result.first_telegram_id == 0:
                try:
                    await self.store.game.submit_system_word(game_id)
                except Exception:
                    pass  # игра продолжается даже если системный игрок не нашёл слово

            return json_response(
                data=GameStartResponseSchema().dump(result)
            )

        await self.rabbit.publish(
            OutgoingKey.GAME_STARTED,
            GameStartedEvent(
                game_id=game_id,
                chat_id=d["chat_id"],
                player_ids=[telegram_id],
            ),
        )
        lobby_deadline = dt.now(tz=timezone.utc) + timedelta(seconds=30)
        self.scheduler.schedule_lobby(game_id, lobby_deadline)

        return json_response(
            data=GameCreateResponseSchema().dump(
                {"game_id": game_id, "chat_id": d["chat_id"], "telegram_id": telegram_id}
            )
        )


class GameDetailView(GameWebView):
    """GET /game_web/games/{game_id}"""
    async def get(self):
        game_id = int(self.request.match_info["game_id"])
        game = await self.store.game.get_game_detail(game_id)
        if game is None:
            return error_json_response(
                http_status=404,
                status="not_found",
                message=f"Game {game_id} not found",
            )
        return json_response(data=game)


class GameJoinView(GameWebView):
    """POST /game_web/games/{game_id}/join"""
    @request_schema(GameJoinRequestSchema)
    async def post(self):
        game_id = int(self.request.match_info["game_id"])
        d = self.data
        try:
            await self.store.game.join_game(
                game_id=game_id,
                chat_id=d["chat_id"],
                telegram_id=self.tg_user["tg_id"],
                username=self.tg_user.get("username"),
                firstname=self.tg_user["first_name"],
            )
        except GameNotFoundError as e:
            return error_json_response(
                http_status=404, status="not_found", message=str(e)
            )
        except GameNotWaitingError as e:
            return error_json_response(
                http_status=409, status="conflict", message=str(e)
            )
        except PlayerAlreadyInGameError as e:
            return error_json_response(
                http_status=409, status="conflict", message=str(e)
            )

        await self.rabbit.publish(
            OutgoingKey.PLAYER_JOINED,
            PlayerJoinedEvent(
                game_id=game_id,
                chat_id=d["chat_id"],
                telegram_id=self.tg_user["tg_id"],
                firstname=self.tg_user["first_name"],
            ),
        )
        return json_response(
            data=GameJoinResponseSchema().dump(
                {"game_id": game_id, "chat_id": d["chat_id"], "telegram_id": self.tg_user["tg_id"]}
            )
        )


class GameStartView(GameWebView):
    """POST /game_web/games/{game_id}/start"""
    async def post(self):
        game_id = int(self.request.match_info["game_id"])
        telegram_id = self.tg_user["tg_id"]
        try:
            result = await self.store.game.start_game(
                game_id=game_id,
                telegram_id=telegram_id,
            )
        except GameNotFoundError as e:
            return error_json_response(
                http_status=404, status="not_found", message=str(e)
            )
        except GameAlreadyFinishedError as e:
            return error_json_response(
                http_status=409, status="conflict", message=str(e)
            )
        except GameNotWaitingError as e:
            return error_json_response(
                http_status=409, status="conflict", message=str(e)
            )
        except NotEnoughPlayersError as e:
            return error_json_response(
                http_status=400, status="bad_request", message=str(e)
            )
        except PlayerNotFoundError as e:
            return error_json_response(
                http_status=404, status="not_found", message=str(e)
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
        self.scheduler.cancel_lobby(game_id)
        self.scheduler.schedule(result.first_round_id, result.deadline_at)

        return json_response(data=GameStartResponseSchema().dump(result))


class GameStopView(GameWebView):
    """POST /game_web/games/{game_id}/stop"""
    async def post(self):
        game_id = int(self.request.match_info["game_id"])
        telegram_id = self.tg_user["tg_id"]

        game = await self.store.game.get_game_by_id(game_id)
        if game is None:
            return error_json_response(
                http_status=404,
                status="not_found",
                message=f"Game {game_id} not found",
            )
        chat_id = game["chat_id"]

        try:
            result_game_id, round_id = await self.store.game.stop_game(
                chat_id=chat_id,
                telegram_id=telegram_id,
            )
        except GameNotFoundError as e:
            return error_json_response(
                http_status=404, status="not_found", message=str(e)
            )
        except PlayerNotFoundError as e:
            return error_json_response(
                http_status=404, status="not_found", message=str(e)
            )

        if round_id is not None:
            self.scheduler.cancel(round_id)
        self.scheduler.cancel_lobby(result_game_id)

        await self.rabbit.publish(
            OutgoingKey.GAME_STOPPED,
            GameStoppedEvent(
                game_id=result_game_id,
                chat_id=chat_id,
                stopped_by_telegram_id=telegram_id,
            ),
        )
        return json_response(
            data=GameStopResponseSchema().dump(
                {"game_id": result_game_id, "chat_id": chat_id, "stopped_by_telegram_id": telegram_id}
            )
        )


class WordSubmitView(GameWebView):
    """POST /game_web/games/{game_id}/words"""
    @request_schema(WordSubmitRequestSchema)
    async def post(self):
        game_id = int(self.request.match_info["game_id"])
        d = self.data

        try:
            result = await self.store.game.submit_word(
                game_id=game_id,
                telegram_id=self.tg_user["tg_id"],
                word=d["word"],
                response_time_ms=d["response_time_ms"],
            )
        except GameNotFoundError as e:
            return error_json_response(
                http_status=404, status="not_found", message=str(e)
            )
        except NotYourTurnError as e:
            return error_json_response(
                http_status=403, status="forbidden", message=str(e)
            )
        except WrongRoundStatusError as e:
            return error_json_response(
                http_status=409, status="conflict", message=str(e)
            )
        except DictionaryCheckError as e:
            return json_response(
                data=WordSubmitInvalidResponseSchema().dump(
                    {"status": "invalid_word", "time_remaining_ms": e.time_remaining_ms}
                ),
                status=400,
            )
        except InvalidWordError as e:
            return error_json_response(
                http_status=400, status="bad_request", message=str(e)
            )
        except PlayerNotFoundError as e:
            return error_json_response(
                http_status=404, status="not_found", message=str(e)
            )

        # проверяем режим игры для solo-обработки
        game_info = await self.store.game.get_game_by_id(game_id)
        game_mode = game_info.get("mode", "group") if game_info else "group"

        if game_mode == "solo":
            # сразу делаем ход системы
            solo_result = await self.store.game.submit_system_word(game_id)
            return json_response(
                data=SoloWordSubmitResponseSchema().dump(solo_result)
            )

        # group / duel - стандартный путь
        await self.rabbit.publish(
            OutgoingKey.WORD_SUBMIT_RESULT,
            WordSubmitResultEvent(
                game_id=game_id,
                chat_id=result.chat_id,
                round_id=result.round_id,
                word_id=result.word_id,
                word=result.word,
                author_telegram_id=self.tg_user["tg_id"],
                vote_deadline_at=result.vote_deadline_at.isoformat(),
            ),
        )
        self.scheduler.reschedule(result.round_id, result.vote_deadline_at)

        return json_response(data=WordSubmitResponseSchema().dump(result))


class VoteView(GameWebView):
    """POST /game_web/games/{game_id}/votes"""
    @request_schema(VoteRequestSchema)
    async def post(self):
        game_id = int(self.request.match_info["game_id"])
        d = self.data

        try:
            result = await self.store.game.submit_vote(
                game_id=game_id,
                word_id=d["word_id"],
                telegram_id=self.tg_user["tg_id"],
                vote=d["vote"],
            )
        except AlreadyVotedError as e:
            return error_json_response(
                http_status=409, status="conflict", message=str(e)
            )
        except WrongRoundStatusError as e:
            return error_json_response(
                http_status=409, status="conflict", message=str(e)
            )
        except PlayerNotFoundError as e:
            return error_json_response(
                http_status=404, status="not_found", message=str(e)
            )

        if result.voting_closed:
            await self.rabbit.publish(
                OutgoingKey.ROUND_RESULT,
                RoundResultEvent(
                    game_id=game_id,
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
                        game_id=game_id,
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

        return json_response(data=VoteResponseSchema().dump(result))


class ChatCollectionView(GameWebView):
    """GET /game_web/chats"""
    async def get(self):
        chats = await self.store.game.list_chats()
        return json_response(data={"chats": chats})


class RulesView(GameWebView):
    """GET/PUT /game_web/chats/{chat_id}/rules"""
    async def get(self):
        chat_id = int(self.request.match_info["chat_id"])
        rule = await self.store.game.get_rule_for_chat(chat_id)
        if rule is None:
            return error_json_response(
                http_status=404,
                status="not_found",
                message=f"No rules found for chat {chat_id}",
            )
        return json_response(data=rule)

    @request_schema(RuleUpdateRequestSchema)
    async def put(self):
        chat_id = int(self.request.match_info["chat_id"])
        d = self.data
        rule = await self.store.game.update_rule(
            chat_id=chat_id,
            answer_delay=d["answer_delay"],
            vote_delay=d["vote_delay"],
            vote_threshold=d["vote_threshold"],
            language=d.get("language"),
            time_decrement=d.get("time_decrement"),
        )
        return json_response(data=rule)


class LeaderboardView(GameWebView):
    """GET /game_web/leaderboard"""
    async def get(self):
        q = self.request.rel_url.query
        limit = min(100, max(1, int(q.get("limit", "50"))))
        rows = await self.store.game.get_leaderboard(limit=limit)
        return json_response(
            data={"leaderboard": LeaderboardEntrySchema(many=True).dump(rows)}
        )


class UserSearchView(GameWebView):
    """GET /game_web/users/search?username=...&chat_id=..."""
    async def get(self):
        q = self.request.rel_url.query
        username = q.get("username", "").strip()
        raw_chat_id = q.get("chat_id")
        if not username:
            return error_json_response(
                http_status=400,
                status="bad_request",
                message="username query param is required",
            )
        chat_id = int(raw_chat_id) if raw_chat_id else self.tg_user["tg_id"]
        user = await self.store.game.find_user_by_username(username, chat_id)
        if user is None:
            return error_json_response(
                http_status=404,
                status="not_found",
                message=f"User @{username} not found",
            )
        return json_response(data=user)


class DuelInviteView(GameWebView):
    """POST /game_web/duels/invite"""
    @request_schema(DuelInviteRequestSchema)
    async def post(self):
        d = self.data
        game_id = d["game_id"]
        inviter_tg_id = self.tg_user["tg_id"]
        inviter_firstname = self.tg_user["first_name"]

        invitee_tg_id = d.get("invitee_telegram_id")
        invitee_username = d.get("invitee_username")

        if invitee_tg_id is None and invitee_username is None:
            return error_json_response(
                http_status=400,
                status="bad_request",
                message="Provide invitee_telegram_id or invitee_username",
            )

        # если задан username - ищем telegram_id
        if invitee_tg_id is None:
            # Поиск в личном чате приглашающего
            user = await self.store.game.find_user_by_username(
                invitee_username, inviter_tg_id
            )
            if user is None:
                # не нашли - сообщаем отправителю
                game_info = await self.store.game.get_game_by_id(game_id)
                chat_id = game_info["chat_id"] if game_info else inviter_tg_id
                await self.rabbit.publish(
                    OutgoingKey.DUEL_INVITE_FAILED,
                    DuelInviteFailedEvent(
                        game_id=game_id,
                        inviter_telegram_id=inviter_tg_id,
                        inviter_chat_id=chat_id,
                        invitee_telegram_id=0,
                    ),
                )
                return error_json_response(
                    http_status=404,
                    status="not_found",
                    message=f"User @{invitee_username} not found",
                )
            invitee_tg_id = user["telegram_id"]

        try:
            invite = await self.store.game.create_duel_invite(
                game_id=game_id,
                inviter_telegram_id=inviter_tg_id,
                invitee_telegram_id=invitee_tg_id,
            )
        except GameNotFoundError as e:
            return error_json_response(
                http_status=404, status="not_found", message=str(e)
            )

        await self.rabbit.publish(
            OutgoingKey.DUEL_INVITE_SENT,
            DuelInviteSentEvent(
                game_id=game_id,
                inviter_telegram_id=inviter_tg_id,
                invitee_telegram_id=invitee_tg_id,
                invitee_personal_chat_id=invitee_tg_id,
                inviter_firstname=inviter_firstname,
                token=invite.token,
            ),
        )

        return json_response(
            data=DuelInviteResponseSchema().dump(invite)
        )


class DuelInviteAcceptView(GameWebView):
    """POST /game_web/duels/invite/{token}/accept"""
    async def post(self):
        token = self.request.match_info["token"]
        try:
            game_id = await self.store.game.accept_duel_invite(
                token=token,
                telegram_id=self.tg_user["tg_id"],
                chat_id=self.tg_user["tg_id"],
                username=self.tg_user.get("username"),
                firstname=self.tg_user["first_name"],
            )
        except DuelInviteNotFoundError as e:
            return error_json_response(
                http_status=404, status="not_found", message=str(e)
            )
        except DuelInviteExpiredError as e:
            return error_json_response(
                http_status=410, status="gone", message=str(e)
            )
        except PlayerAlreadyInGameError as e:
            return error_json_response(
                http_status=409, status="conflict", message=str(e)
            )
        except GameNotFoundError as e:
            return error_json_response(
                http_status=404, status="not_found", message=str(e)
            )

        return json_response(data={"game_id": game_id, "status": "accepted"})
