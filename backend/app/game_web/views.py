from __future__ import annotations

from datetime import datetime as dt, timedelta, timezone

from aiohttp_apispec import request_schema

from app.game_web.schemes import (
    GameCreateRequestSchema,
    GameCreateResponseSchema,
    GameJoinRequestSchema,
    GameJoinResponseSchema,
    GameStartRequestSchema,
    GameStartResponseSchema,
    GameStopRequestSchema,
    GameStopResponseSchema,
    RuleUpdateRequestSchema,
    VoteRequestSchema,
    VoteResponseSchema,
    WordSubmitRequestSchema,
    WordSubmitResponseSchema,
)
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
    GameStartedEvent,
    GameStoppedEvent,
    OutgoingKey,
    PlayerJoinedEvent,
    RoundResultEvent,
    RoundStartedEvent,
    WordSubmitResultEvent,
)
from app.web.app import View
from app.web.utils import error_json_response, json_response


class GameWebView(View):
    @property
    def rabbit(self):
        return self.store.rabbit

    @property
    def scheduler(self):
        return self.request.app.scheduler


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
        try:
            game_id, telegram_id = await self.store.game.create_game(
                chat_id=d["chat_id"],
                chat_type=d["chat_type"],
                telegram_id=d["telegram_id"],
                username=d.get("username"),
                firstname=d["firstname"],
            )
        except GameAlreadyExistsError as e:
            return error_json_response(
                http_status=409, status="conflict", message=str(e)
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
    """GET /game_web/games/{game_id} - детали игры"""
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
    """POST /game_web/games/{game_id}/join - вступить в игру"""
    @request_schema(GameJoinRequestSchema)
    async def post(self):
        game_id = int(self.request.match_info["game_id"])
        d = self.data
        try:
            await self.store.game.join_game(
                game_id=game_id,
                chat_id=d["chat_id"],
                telegram_id=d["telegram_id"],
                username=d.get("username"),
                firstname=d["firstname"],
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
                telegram_id=d["telegram_id"],
                firstname=d["firstname"],
            ),
        )
        return json_response(
            data=GameJoinResponseSchema().dump(
                {"game_id": game_id, "chat_id": d["chat_id"], "telegram_id": d["telegram_id"]}
            )
        )


class GameStartView(GameWebView):
    """POST /game_web/games/{game_id}/start - запустить игру"""
    @request_schema(GameStartRequestSchema)
    async def post(self):
        game_id = int(self.request.match_info["game_id"])
        telegram_id = self.data["telegram_id"]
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
    """POST /game_web/games/{game_id}/stop - принудительно остановить игру"""
    @request_schema(GameStopRequestSchema)
    async def post(self):
        game_id = int(self.request.match_info["game_id"])
        telegram_id = self.data["telegram_id"]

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
    """POST /game_web/games/{game_id}/words - предложить слово"""
    @request_schema(WordSubmitRequestSchema)
    async def post(self):
        game_id = int(self.request.match_info["game_id"])
        d = self.data

        try:
            result = await self.store.game.submit_word(
                game_id=game_id,
                telegram_id=d["telegram_id"],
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
        except InvalidWordError as e:
            return error_json_response(
                http_status=400, status="bad_request", message=str(e)
            )
        except PlayerNotFoundError as e:
            return error_json_response(
                http_status=404, status="not_found", message=str(e)
            )

        await self.rabbit.publish(
            OutgoingKey.WORD_SUBMIT_RESULT,
            WordSubmitResultEvent(
                game_id=game_id,
                chat_id=result.chat_id,
                round_id=result.round_id,
                word_id=result.word_id,
                word=result.word,
                author_telegram_id=d["telegram_id"],
                vote_deadline_at=result.vote_deadline_at.isoformat(),
            ),
        )
        self.scheduler.reschedule(result.round_id, result.vote_deadline_at)

        return json_response(data=WordSubmitResponseSchema().dump(result))


class VoteView(GameWebView):
    """POST /game_web/games/{game_id}/votes - проголосовать за слово"""
    @request_schema(VoteRequestSchema)
    async def post(self):
        game_id = int(self.request.match_info["game_id"])
        d = self.data

        try:
            result = await self.store.game.submit_vote(
                game_id=game_id,
                word_id=d["word_id"],
                telegram_id=d["telegram_id"],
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
    """GET /game_web/chats - список чатов с правилами"""
    async def get(self):
        chats = await self.store.game.list_chats()
        return json_response(data={"chats": chats})


class RulesView(GameWebView):
    """GET/PUT /game_web/chats/{chat_id}/rules - правила чата"""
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
        )
        return json_response(data=rule)
