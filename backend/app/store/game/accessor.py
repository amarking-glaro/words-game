from __future__ import annotations

import random
from datetime import datetime, timedelta, timezone
from typing import TYPE_CHECKING, TypeVar

from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from app.base.base_accessor import BaseAccessor
from app.store.database.models import (
    Chat,
    ChatTypeEnum,
    Game,
    Player,
    Round,
    RoundEnum,
    Rule,
    StatusEnum,
    TgUser,
    Vote,
    VoteEnum,
    Word,
)

from app.store.game.dataclasses import (
    GameNotFoundError,
    GameAlreadyExistsError,
    GameNotWaitingError,
    GameAlreadyFinishedError,
    NotEnoughPlayersError,
    PlayerNotFoundError,
    PlayerAlreadyInGameError,
    NotYourTurnError,
    WrongRoundStatusError,
    InvalidWordError,
    AlreadyVotedError
)

from app.store.game.dataclasses import (
    GameStartResult,
    WordSubmitResult,
    VoteResult,
    LobbyTimeoutResult,
    RoundTimeoutResult
)

if TYPE_CHECKING:
    from app.web.app import Application


T = TypeVar('T', VoteResult, RoundTimeoutResult)


class GameAccessor(BaseAccessor):
    MIN_PLAYERS = 2

    def __init__(self, app: "Application") -> None:
        super().__init__(app)

    def _now(self) -> datetime:
        return datetime.now(tz=timezone.utc)

    def _session(self):
        return self.app.database.session()

    async def _get_rule(self, session, chat_id: int) -> Rule:
        """Правила чата; если нет - создать с дефолтами"""
        result = await session.execute(
            select(Rule).where(Rule.chat_id == chat_id)
        )
        rule = result.scalar_one_or_none()
        if rule is None:
            rule = Rule(
                chat_id=chat_id,
                answer_delay=30,
                vote_delay=20,
                vote_threshold=0.5,
                rules={},
            )
            session.add(rule)
            await session.flush()
        return rule

    async def _get_or_create_chat(
        self, session, chat_id: int, chat_type: str
    ) -> Chat:
        result = await session.execute(
            select(Chat).where(Chat.chat_id == chat_id)
        )
        chat = result.scalar_one_or_none()
        if chat is None:
            chat = Chat(chat_id=chat_id, type=ChatTypeEnum(chat_type))
            session.add(chat)
            await session.flush()
        return chat

    async def _get_or_create_tg_user(
        self,
        session,
        telegram_id: int,
        chat_id: int,
        username: str | None,
        firstname: str,
    ) -> TgUser:
        result = await session.execute(
            select(TgUser).where(
                TgUser.telegram_id == telegram_id,
                TgUser.chat_id == chat_id,
            )
        )
        user = result.scalar_one_or_none()
        if user is None:
            user = TgUser(
                telegram_id=telegram_id,
                chat_id=chat_id,
                username=username,
                firstname=firstname,
            )
            session.add(user)
            await session.flush()
        else:
            user.username = username
            user.firstname = firstname
        return user

    async def _active_players(self, session, game_id: int) -> list[Player]:
        """Активные игроки, отсортированные по turn_order"""
        result = await session.execute(
            select(Player)
            .where(Player.game_id == game_id, Player.is_active == True)
            .options(selectinload(Player.user))
            .order_by(Player.turn_order)
        )
        return list(result.scalars().all())

    async def _current_round(self, session, game_id: int) -> Round | None:
        result = await session.execute(
            select(Round)
            .where(
                Round.game_id == game_id,
                Round.status.in_([RoundEnum.waiting_word, RoundEnum.voting]),
            )
            .options(selectinload(Round.word))
            .order_by(Round.started_at.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def _round_number(self, session, game_id: int, round_id: int) -> int:
        """Порядковый номер раунда внутри игры (1-based)"""
        result = await session.execute(
            select(func.count(Round.round_id)).where(
                Round.game_id == game_id,
                Round.round_id <= round_id,
            )
        )
        return result.scalar_one()

    async def _last_accepted_word(self, session, game_id: int) -> Word | None:
        result = await session.execute(
            select(Word)
            .join(Player, Word.player_id == Player.player_id)
            .where(
                Player.game_id == game_id,
                Word.vote_result == VoteEnum.accepted,
            )
            .order_by(Word.submitted_at.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def _create_round(
        self,
        session,
        game_id: int,
        player: Player,
        answer_delay: int,
    ) -> Round:
        now = self._now()
        round_ = Round(
            game_id=game_id,
            current_player_id=player.player_id,
            word_id=None,
            started_at=now,
            deadline_at=now + timedelta(seconds=answer_delay),
            status=RoundEnum.waiting_word,
        )
        session.add(round_)
        await session.flush()
        return round_

    def _next_player(self, active: list[Player], current: Player) -> Player:
        """Следующий по turn_order (циклически, среди активных)"""
        orders = [p.turn_order for p in active]
        current_idx = orders.index(current.turn_order)
        return active[(current_idx + 1) % len(active)]

    def _next_after_eliminated(
        self, active: list[Player], eliminated_order: int
    ) -> Player:
        """
        Первый активный игрок с turn_order > eliminated_order,
        или первый в списке если таких нет
        """
        candidates = [p for p in active if p.turn_order > eliminated_order]
        return candidates[0] if candidates else active[0]

    async def _build_leaderboard(self, session, game_id: int) -> list[dict]:
        result = await session.execute(
            select(Player)
            .where(Player.game_id == game_id)
            .options(
                selectinload(Player.user),
                selectinload(Player.words),
                selectinload(Player.eliminated_round),
            )
        )
        players = list(result.scalars().all())

        rows = []
        for p in players:
            accepted = [
                w for w in p.words if w.vote_result == VoteEnum.accepted
            ]
            times = [w.response_time_ms for w in accepted if w.response_time_ms]
            rows.append(
                {
                    "telegram_id": p.user.telegram_id,
                    "firstname": p.user.firstname,
                    "username": p.user.username,
                    "word_count": len(accepted),
                    "best_time_ms": min(times) if times else None,
                    "eliminated_round_started_at": (
                        p.eliminated_round.started_at.isoformat()
                        if p.eliminated_round
                        else None
                    ),
                }
            )

        rows.sort(
            key=lambda r: (
                -r["word_count"],
                r["best_time_ms"] or float("inf"),
            )
        )
        return rows
    
    async def _next_round_or_end_game(
            self,
            session,
            game: Game,
            current_player: Player,
            active_players: list[Player],
            base: T,
            rule: Rule
        ) -> T:
        """
        Определяет, нужно ли проводить следующий раунд или заканчивать игру
        """
        if len(active_players) == 1:
            winner = active_players[0]
            game.status = StatusEnum.finished
            game.winner_player_id = winner.player_id
            base.game_finished = True
            base.winner_telegram_id = winner.user.telegram_id
            base.leaderboard = await self._build_leaderboard(
                session, game.game_id
            )
            return base

        if base.accepted:
            # слово принято: следующий по очереди после автора
            next_player = self._next_player(active_players, current_player)
        else:
            # слово отклонено или таймаут без слова
            next_player = self._next_after_eliminated(
                active_players, current_player.turn_order
            )

        next_round = await self._create_round(
            session, game.game_id, next_player, rule.answer_delay
        )
        base.next_round_id = next_round.round_id
        base.next_telegram_id = next_player.user.telegram_id
        base.next_deadline_at = next_round.deadline_at
        return base


    async def create_game(
        self,
        chat_id: int,
        chat_type: str,
        telegram_id: int,
        username: str | None,
        firstname: str,
    ) -> tuple[int, int]:
        """
        Создать новую игру в чате
        Возвращает (game_id, telegram_id создателя)
        Raises: GameAlreadyExistsError
        """
        async with self._session() as session:
            async with session.begin():
                existing = await session.execute(
                    select(Game).where(
                        Game.chat_id == chat_id,
                        Game.status != StatusEnum.finished,
                    )
                )
                if existing.scalar_one_or_none() is not None:
                    raise GameAlreadyExistsError(
                        f"Active game already exists in chat {chat_id}"
                    )

                await self._get_or_create_chat(session, chat_id, chat_type)
                user = await self._get_or_create_tg_user(
                    session, telegram_id, chat_id, username, firstname
                )

                game = Game(chat_id=chat_id, status=StatusEnum.waiting)
                session.add(game)
                await session.flush()

                player = Player(
                    game_id=game.game_id,
                    user_id=user.user_id,
                    turn_order=1,
                    is_active=True,
                )
                session.add(player)
                await session.flush()

                return game.game_id, telegram_id

    async def join_game(
        self,
        game_id: int,
        chat_id: int,
        telegram_id: int,
        username: str | None,
        firstname: str,
    ) -> int:
        """
        Игрок присоединяется к ожидающей игре
        Возвращает telegram_id
        Raises: GameNotFoundError, GameNotWaitingError, PlayerAlreadyInGameError
        """
        async with self._session() as session:
            async with session.begin():
                result = await session.execute(
                    select(Game)
                    .where(Game.game_id == game_id)
                    .with_for_update()
                )
                game = result.scalar_one_or_none()
                if game is None:
                    raise GameNotFoundError(f"Game {game_id} not found")
                if game.status != StatusEnum.waiting:
                    raise GameNotWaitingError(
                        f"Game {game_id} is not accepting players"
                    )

                user = await self._get_or_create_tg_user(
                    session, telegram_id, chat_id, username, firstname
                )

                already = await session.execute(
                    select(Player).where(
                        Player.game_id == game_id,
                        Player.user_id == user.user_id,
                    )
                )
                if already.scalar_one_or_none() is not None:
                    raise PlayerAlreadyInGameError(
                        f"User {telegram_id} already in game {game_id}"
                    )

                count_result = await session.execute(
                    select(func.count(Player.player_id)).where(
                        Player.game_id == game_id
                    )
                )
                turn_order = count_result.scalar_one() + 1

                player = Player(
                    game_id=game_id,
                    user_id=user.user_id,
                    turn_order=turn_order,
                    is_active=True,
                )
                session.add(player)
                return telegram_id

    async def start_game(
        self,
        game_id: int,
        telegram_id: int,
    ) -> GameStartResult:
        """
        Перемешать порядок, создать первый раунд, перевести игру в answering
        Raises: GameNotFoundError, GameNotWaitingError, NotEnoughPlayersError
        """
        async with self._session() as session:
            async with session.begin():
                result = await session.execute(
                    select(Game)
                    .where(Game.game_id == game_id)
                    .with_for_update()
                    .options(
                        selectinload(Game.players).selectinload(Player.user)
                    )
                )
                game = result.scalar_one_or_none()
                if game is None:
                    raise GameNotFoundError(f"Game {game_id} not found")
                if game.status == StatusEnum.finished:
                    raise GameAlreadyFinishedError(
                        f"Game {game_id} is already finished"
                    )
                if game.status != StatusEnum.waiting:
                    raise GameNotWaitingError(
                        f"Game {game_id} is already started"
                    )

                players = list(game.players)
                player_ids = [p.user.telegram_id for p in players]
                if telegram_id not in player_ids:
                    raise PlayerNotFoundError(
                        f"User {telegram_id} is not a player in game {game_id}"
                    )

                if len(players) < self.MIN_PLAYERS:
                    raise NotEnoughPlayersError(
                        f"Need at least {self.MIN_PLAYERS} players, "
                        f"got {len(players)}"
                    )

                rule = await self._get_rule(session, game.chat_id)

                shuffled = list(range(1, len(players) + 1))
                random.shuffle(shuffled)
                # set temporary values to avoid unique constraint
                # violations during intermediate states
                for i, player in enumerate(players):
                    player.turn_order = len(players) + 1 + i
                await session.flush()
                for player, order in zip(players, shuffled):
                    player.turn_order = order
                await session.flush()

                game.status = StatusEnum.answering
                active = sorted(players, key=lambda p: p.turn_order)
                first_player = active[0]

                first_round = await self._create_round(
                    session, game_id, first_player, rule.answer_delay
                )

                return GameStartResult(
                    game_id=game_id,
                    chat_id=game.chat_id,
                    player_ids=[p.user.telegram_id for p in players],
                    first_round_id=first_round.round_id,
                    first_telegram_id=first_player.user.telegram_id,
                    deadline_at=first_round.deadline_at,
                )

    async def submit_word(
        self,
        game_id: int,
        telegram_id: int,
        word: str,
        response_time_ms: int,
    ) -> WordSubmitResult:
        """
        Принять слово, перевести раунд в voting
        Raises: GameNotFoundError, PlayerNotFoundError, NotYourTurnError,
                WrongRoundStatusError, InvalidWordError
        """
        async with self._session() as session:
            async with session.begin():
                game_result = await session.execute(
                    select(Game)
                    .where(Game.game_id == game_id)
                    .with_for_update()
                )
                game = game_result.scalar_one_or_none()
                if game is None:
                    raise GameNotFoundError(f"Game {game_id} not found")

                round_ = await self._current_round(session, game_id)
                if round_ is None or round_.status != RoundEnum.waiting_word:
                    raise WrongRoundStatusError(
                        "No active round waiting for a word"
                    )
                if self._now() > round_.deadline_at:
                    raise WrongRoundStatusError("Answer deadline has passed")

                user_result = await session.execute(
                    select(TgUser).where(
                        TgUser.telegram_id == telegram_id,
                        TgUser.chat_id == game.chat_id,
                    )
                )
                user = user_result.scalar_one_or_none()
                if user is None:
                    raise PlayerNotFoundError(
                        f"User {telegram_id} not in chat {game.chat_id}"
                    )

                player_result = await session.execute(
                    select(Player).where(
                        Player.game_id == game_id,
                        Player.user_id == user.user_id,
                        Player.is_active == True,
                    )
                )
                player = player_result.scalar_one_or_none()
                if player is None:
                    raise PlayerNotFoundError(
                        f"Active player not found for {telegram_id}"
                    )

                if round_.current_player_id != player.player_id:
                    raise NotYourTurnError(f"It's not {telegram_id}'s turn")

                # проверка буквы
                last_word = await self._last_accepted_word(session, game_id)
                i = 1
                if last_word is not None:
                    required = last_word.word[-i].lower()
                    while required in ("ъ", "ы", "ь"):
                        i += 1
                        if i >= len(last_word.word):
                            break
                        required = last_word.word[-i].lower()
                    else:
                        if word[0].lower() != required:
                            raise InvalidWordError(
                                f"Word must start with '{required}', "
                                f"got '{word[0].lower()}'"
                            )

                # проверка повтора
                rule = await self._get_rule(session, game.chat_id)
                used = await session.execute(
                    select(Word)
                    .join(Player, Word.player_id == Player.player_id)
                    .where(
                        Player.game_id == game_id,
                        Word.vote_result == VoteEnum.accepted,
                        func.lower(Word.word) == word.lower(),
                    )
                )
                if used.scalar_one_or_none() is not None:
                    raise InvalidWordError(
                        f"Word '{word}' was already used in this game"
                    )

                new_word = Word(
                    player_id=player.player_id,
                    word=word,
                    response_time_ms=response_time_ms,
                    vote_result=VoteEnum.pending,
                )
                session.add(new_word)
                await session.flush()

                now = self._now()
                vote_deadline = now + timedelta(seconds=rule.vote_delay)
                round_.word_id = new_word.word_id
                round_.status = RoundEnum.voting
                round_.deadline_at = vote_deadline

                return WordSubmitResult(
                    word_id=new_word.word_id,
                    word=new_word.word,
                    chat_id=game.chat_id,
                    round_id=round_.round_id,
                    vote_deadline_at=vote_deadline,
                )

    async def submit_vote(
        self,
        game_id: int,
        word_id: int,
        telegram_id: int,
        vote: bool,
    ) -> VoteResult:
        """
        Принять голос, если все проголосовали - закрыть голосование,
        выбить игрока или перейти к следующему раунду / завершить игру
        Raises: GameNotFoundError, PlayerNotFoundError,
                WrongRoundStatusError, AlreadyVotedError
        """
        async with self._session() as session:
            async with session.begin():
                game_result = await session.execute(
                    select(Game)
                    .where(Game.game_id == game_id)
                    .with_for_update()
                )
                game = game_result.scalar_one_or_none()
                if game is None:
                    raise GameNotFoundError(f"Game {game_id} not found")

                round_ = await self._current_round(session, game_id)
                if round_ is None or round_.status != RoundEnum.voting:
                    raise WrongRoundStatusError("No active voting round")
                if self._now() > round_.deadline_at:
                    raise WrongRoundStatusError("Voting deadline has passed")

                user_result = await session.execute(
                    select(TgUser).where(
                        TgUser.telegram_id == telegram_id,
                        TgUser.chat_id == game.chat_id,
                    )
                )
                user = user_result.scalar_one_or_none()
                if user is None:
                    raise PlayerNotFoundError(f"User {telegram_id} not found")

                player_result = await session.execute(
                    select(Player).where(
                        Player.game_id == game_id,
                        Player.user_id == user.user_id,
                        Player.is_active == True,
                    )
                )
                player = player_result.scalar_one_or_none()
                if player is None:
                    raise PlayerNotFoundError(
                        f"Active player not found for {telegram_id}"
                    )

                if player.player_id == round_.current_player_id:
                    raise AlreadyVotedError(
                        f"Player {telegram_id} is the word author and cannot vote"
                    )

                existing_vote = await session.execute(
                    select(Vote).where(
                        Vote.word_id == word_id,
                        Vote.player_id == player.player_id,
                    )
                )
                if existing_vote.scalar_one_or_none() is not None:
                    raise AlreadyVotedError(
                        f"Player {telegram_id} already voted for word {word_id}"
                    )

                now = self._now()
                new_vote = Vote(
                    word_id=word_id,
                    player_id=player.player_id,
                    vote=vote,
                    started_at=now,
                    deadline_at=round_.deadline_at,
                )
                session.add(new_vote)
                await session.flush()

                # подсчёт голосов
                votes_result = await session.execute(
                    select(Vote).where(Vote.word_id == word_id)
                )
                all_votes = list(votes_result.scalars().all())
                yes_count = sum(1 for v in all_votes if v.vote)
                no_count = sum(1 for v in all_votes if not v.vote)

                active_players = await self._active_players(session, game_id)
                # автор слова не голосует за своё слово
                voters = [
                    p
                    for p in active_players
                    if p.player_id != round_.current_player_id
                ]
                all_voted = len(all_votes) >= len(voters)

                base = VoteResult(
                    voting_closed=False,
                    accepted=None,
                    word_id=word_id,
                    word=round_.word.word,  # type: ignore[union-attr]
                    chat_id=game.chat_id,
                    round_id=round_.round_id,
                    yes_count=yes_count,
                    no_count=no_count,
                )

                if not all_voted:
                    return base

                # голосование закрыто
                rule = await self._get_rule(session, game.chat_id)
                accepted = (yes_count / len(voters)) > rule.vote_threshold

                word_obj = await session.get(Word, word_id)
                word_obj.vote_result = (
                    VoteEnum.accepted if accepted else VoteEnum.rejected
                )
                round_.status = RoundEnum.done
                round_number = await self._round_number(
                    session, game_id, round_.round_id
                )

                base.voting_closed = True
                base.accepted = accepted
                base.round_number = round_number
                if accepted:
                    base.last_word = round_.word.word  # type: ignore[union-attr]
                else:
                    prev = await self._last_accepted_word(session, game_id)
                    base.last_word = prev.word if prev else None

                # автор текущего раунда
                author_result = await session.execute(
                    select(Player)
                    .where(Player.player_id == round_.current_player_id)
                    .options(selectinload(Player.user))
                )
                author = author_result.scalar_one()

                if not accepted:
                    author.is_active = False
                    author.eliminated_round_id = round_.round_id
                    await session.flush()
                    base.eliminated_telegram_id = author.user.telegram_id
                    base.reason = "vote_rejected"
                    # обновить список после выбывания
                    active_players = await self._active_players(
                        session, game_id
                    )

                return await self._next_round_or_end_game(session, game,
                                                        author, active_players,
                                                        base, rule)

    async def handle_round_timeout(
        self, round_id: int
    ) -> RoundTimeoutResult | None:
        """
        Вызывается планировщиком, когда deadline_at раунда истёк.
        - waiting_word: игрок не успел подать слово - выбывает (timeout)
        - voting: голосование не завершилось - итог по имеющимся голосам
        Возвращает None, если раунд уже завершён.
        Raises: GameNotFoundError
        """
        async with self._session() as session:
            async with session.begin():
                round_result = await session.execute(
                    select(Round)
                    .where(Round.round_id == round_id)
                    .with_for_update()
                    .options(
                        selectinload(Round.current_player).selectinload(
                            Player.user
                        ),
                        selectinload(Round.game),
                        selectinload(Round.word),
                    )
                )
                round_ = round_result.scalar_one_or_none()
                if round_ is None:
                    raise GameNotFoundError(f"Round {round_id} not found")

                if round_.status in (RoundEnum.done, RoundEnum.timeout):
                    return None

                game = round_.game
                if game.status == StatusEnum.finished:
                    return None
                eliminated = round_.current_player
                rule = await self._get_rule(session, game.chat_id)
                round_number = await self._round_number(
                    session, game.game_id, round_id
                )

                if round_.status == RoundEnum.waiting_word:
                    # игрок не подал слово - выбывает по таймауту
                    round_.status = RoundEnum.timeout
                    eliminated.is_active = False
                    eliminated.eliminated_round_id = round_id
                    await session.flush()

                    active_players = await self._active_players(
                        session, game.game_id
                    )
                    prev = await self._last_accepted_word(session, game.game_id)
                    base = RoundTimeoutResult(
                        game_id=game.game_id,
                        chat_id=game.chat_id,
                        round_id=round_id,
                        round_number=round_number,
                        eliminated_telegram_id=eliminated.user.telegram_id,
                        last_word=prev.word if prev else None,
                    )

                else:  # RoundEnum.voting
                    # голосование не завершилось - считаем по имеющимся голосам
                    votes_result = await session.execute(
                        select(Vote).where(Vote.word_id == round_.word_id)
                    )
                    all_votes = list(votes_result.scalars().all())
                    yes_count = sum(1 for v in all_votes if v.vote)
                    no_count = sum(1 for v in all_votes if not v.vote)

                    all_active = await self._active_players(
                        session, game.game_id
                    )
                    voters = [
                        p
                        for p in all_active
                        if p.player_id != round_.current_player_id
                    ]
                    # никто не проголосовал - слово принимается по умолчанию,
                    # если голоса есть - применяем порог
                    if not all_votes:
                        accepted = True
                    elif voters:
                        accepted = (yes_count / len(voters)) > rule.vote_threshold
                    else:
                        accepted = True

                    word_obj: Word = round_.word  # type: ignore[assignment]
                    word_obj.vote_result = (
                        VoteEnum.accepted if accepted else VoteEnum.rejected
                    )
                    round_.status = RoundEnum.done

                    if accepted:
                        last_word = word_obj.word
                    else:
                        prev = await self._last_accepted_word(session, game.game_id)
                        last_word = prev.word if prev else None
                    base = RoundTimeoutResult(
                        game_id=game.game_id,
                        chat_id=game.chat_id,
                        round_id=round_id,
                        round_number=round_number,
                        accepted=accepted,
                        word_id=round_.word_id,
                        word=word_obj.word,
                        yes_count=yes_count,
                        no_count=no_count,
                        last_word=last_word,
                    )

                    if not accepted:
                        eliminated.is_active = False
                        eliminated.eliminated_round_id = round_id
                        await session.flush()
                        base.eliminated_telegram_id = eliminated.user.telegram_id
                        active_players = await self._active_players(
                            session, game.game_id
                        )
                    else:
                        active_players = all_active

                return await self._next_round_or_end_game(session, game,
                                                        eliminated, active_players,
                                                        base, rule)

    async def auto_start_game(self, game_id: int) -> GameStartResult | None:
        """
        Вызывается после истечения таймера начала игры.
        Возвращает None, если игра уже не в статусе waiting.
        """
        async with self._session() as session:
            async with session.begin():
                result = await session.execute(
                    select(Game)
                    .where(Game.game_id == game_id)
                    .with_for_update()
                    .options(
                        selectinload(Game.players).selectinload(Player.user)
                    )
                )
                game = result.scalar_one_or_none()
                if game is None or game.status != StatusEnum.waiting:
                    return None

                players = list(game.players)
                if len(players) < self.MIN_PLAYERS:
                    return None

                rule = await self._get_rule(session, game.chat_id)

                shuffled = list(range(1, len(players) + 1))
                random.shuffle(shuffled)
                for i, player in enumerate(players):
                    player.turn_order = len(players) + 1 + i
                await session.flush()
                for player, order in zip(players, shuffled):
                    player.turn_order = order
                await session.flush()

                game.status = StatusEnum.answering
                active = sorted(players, key=lambda p: p.turn_order)
                first_player = active[0]

                first_round = await self._create_round(
                    session, game_id, first_player, rule.answer_delay
                )

                return GameStartResult(
                    game_id=game_id,
                    chat_id=game.chat_id,
                    player_ids=[p.user.telegram_id for p in players],
                    first_round_id=first_round.round_id,
                    first_telegram_id=first_player.user.telegram_id,
                    deadline_at=first_round.deadline_at,
                )

    async def handle_lobby_timeout(
        self, game_id: int
    ) -> LobbyTimeoutResult | None:
        """
        Вызывается планировщиком после истечения лобби-таймера.
        - Возвращает None если игра уже не в waiting (запущена/остановлена).
        - Если < MIN_PLAYERS: отменяет (status=finished), started=False.
        - Если >= MIN_PLAYERS: автостартует, started=True.
        """
        async with self._session() as session:
            async with session.begin():
                result = await session.execute(
                    select(Game)
                    .where(Game.game_id == game_id)
                    .with_for_update()
                    .options(
                        selectinload(Game.players).selectinload(Player.user)
                    )
                )
                game = result.scalar_one_or_none()
                if game is None or game.status != StatusEnum.waiting:
                    return None

                chat_id = game.chat_id
                players = list(game.players)
                if len(players) < self.MIN_PLAYERS:
                    game.status = StatusEnum.finished
                    return LobbyTimeoutResult(
                        game_id=game_id,
                        chat_id=chat_id,
                        started=False,
                    )

        start = await self.auto_start_game(game_id)
        if start is None:
            return None
        return LobbyTimeoutResult(
            game_id=game_id,
            chat_id=start.chat_id,
            started=True,
            player_ids=start.player_ids,
            first_round_id=start.first_round_id,
            first_telegram_id=start.first_telegram_id,
            deadline_at=start.deadline_at,
        )

    async def stop_game(
        self, chat_id: int, telegram_id: int
    ) -> tuple[int, int | None]:
        """
        Принудительно завершает активную игру в чате.
        Возвращает (game_id, round_id активного раунда | None).
        Raises: GameNotFoundError, PlayerNotFoundError
        """
        async with self._session() as session:
            async with session.begin():
                game_result = await session.execute(
                    select(Game)
                    .where(
                        Game.chat_id == chat_id,
                        Game.status != StatusEnum.finished,
                    )
                    .with_for_update()
                )
                game = game_result.scalar_one_or_none()
                if game is None:
                    raise GameNotFoundError(
                        f"No active game in chat {chat_id}"
                    )

                user_result = await session.execute(
                    select(TgUser).where(
                        TgUser.telegram_id == telegram_id,
                        TgUser.chat_id == chat_id,
                    )
                )
                user = user_result.scalar_one_or_none()
                if user is None:
                    raise PlayerNotFoundError(
                        f"User {telegram_id} not in chat {chat_id}"
                    )

                player_result = await session.execute(
                    select(Player).where(
                        Player.game_id == game.game_id,
                        Player.user_id == user.user_id,
                        Player.is_active == True,
                    )
                )
                if player_result.scalar_one_or_none() is None:
                    raise PlayerNotFoundError(
                        f"User {telegram_id} is not an active player "
                        f"in game {game.game_id}"
                    )

                game.status = StatusEnum.finished

                round_ = await self._current_round(session, game.game_id)
                round_id: int | None = None
                if round_ is not None:
                    round_.status = RoundEnum.timeout
                    round_id = round_.round_id

                return game.game_id, round_id

    async def get_active_game_id(self, chat_id: int) -> int | None:
        async with self._session() as session:
            result = await session.execute(
                select(Game.game_id).where(
                    Game.chat_id == chat_id,
                    Game.status != StatusEnum.finished,
                )
            )
            return result.scalar_one_or_none()

    async def recover_active_games(self) -> list[dict]:
        """
        Recovery-query при старте бэкенда
        Возвращает все незавершённые игры с активным раундом
        """
        async with self._session() as session:
            result = await session.execute(
                select(Game, Round)
                .join(Round, Round.game_id == Game.game_id)
                .where(
                    Game.status.notin_(
                        [StatusEnum.finished, StatusEnum.paused]
                    ),
                    Round.status.in_(
                        [RoundEnum.waiting_word, RoundEnum.voting]
                    ),
                )
                .order_by(Round.started_at.desc())
            )
            return [
                {
                    "game_id": game.game_id,
                    "chat_id": game.chat_id,
                    "game_status": game.status.value,
                    "round_id": round_.round_id,
                    "round_status": round_.status.value,
                    "current_player_id": round_.current_player_id,
                    "word_id": round_.word_id,
                    "deadline_at": round_.deadline_at,
                }
                for game, round_ in result.all()
            ]

    # методы для web-интерфейса

    async def get_game_by_id(self, game_id: int) -> dict | None:
        """Базовая информация об игре по game_id"""
        from app.game_web.schemes import GameListItemSchema

        async with self._session() as session:
            result = await session.execute(
                select(Game)
                .where(Game.game_id == game_id)
                .options(selectinload(Game.players))
            )
            game = result.scalar_one_or_none()
            if game is None:
                return None
            return GameListItemSchema().dump(game)

    async def list_games(
        self,
        status: str | None = None,
        chat_id: int | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[dict], int]:
        """Список игр по страницам. Возвращает (games, total)"""
        from app.game_web.schemes import GameListItemSchema

        async with self._session() as session:
            filters = []
            if status is not None:
                filters.append(Game.status == StatusEnum(status))
            if chat_id is not None:
                filters.append(Game.chat_id == chat_id)

            count_q = select(func.count(Game.game_id))
            if filters:
                count_q = count_q.where(*filters)
            total = (await session.execute(count_q)).scalar_one()

            data_q = select(Game).options(selectinload(Game.players))
            if filters:
                data_q = data_q.where(*filters)
            data_q = (
                data_q
                .order_by(Game.created_at.desc())
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
            games = list((await session.execute(data_q)).scalars().all())
            schema = GameListItemSchema()
            return [schema.dump(g) for g in games], total

    async def get_game_detail(self, game_id: int) -> dict | None:
        """Полная информация об игре: игроки, раунды, слова, голоса"""
        from app.game_web.schemes import GameDetailSchema

        async with self._session() as session:
            result = await session.execute(
                select(Game)
                .where(Game.game_id == game_id)
                .options(
                    selectinload(Game.players).selectinload(Player.user),
                    selectinload(Game.rounds)
                    .selectinload(Round.word)
                    .selectinload(Word.votes),
                )
            )
            game = result.scalar_one_or_none()
            if game is None:
                return None
            game.players.sort(key=lambda p: p.turn_order)
            game.rounds.sort(key=lambda r: r.started_at)
            return GameDetailSchema().dump(game)

    async def list_chats(self) -> list[dict]:
        """Список всех чатов с правилами"""
        from app.game_web.schemes import ChatSchema

        async with self._session() as session:
            result = await session.execute(
                select(Chat).options(selectinload(Chat.rule))
            )
            chats = list(result.scalars().all())
            schema = ChatSchema()
            return [schema.dump(c) for c in chats]

    async def get_rule_for_chat(self, chat_id: int) -> dict | None:
        """Правила чата. None, если правила ещё не заданы"""
        from app.game_web.schemes import RuleSchema

        async with self._session() as session:
            result = await session.execute(
                select(Rule).where(Rule.chat_id == chat_id)
            )
            rule = result.scalar_one_or_none()
            if rule is None:
                return None
            return RuleSchema().dump(rule)

    async def update_rule(
        self,
        chat_id: int,
        answer_delay: int,
        vote_delay: int,
        vote_threshold: float,
    ) -> dict:
        """Обновить или создать правила чата"""
        from app.game_web.schemes import RuleSchema

        async with self._session() as session:
            async with session.begin():
                rule = await self._get_rule(session, chat_id)
                rule.answer_delay = answer_delay
                rule.vote_delay = vote_delay
                rule.vote_threshold = vote_threshold
                await session.flush()
                return RuleSchema().dump(rule)
