from dataclasses import dataclass, field
from datetime import datetime

class GameError(Exception):
    pass


class GameNotFoundError(GameError):
    pass


class GameAlreadyExistsError(GameError):
    pass


class GameNotWaitingError(GameError):
    pass


class GameAlreadyFinishedError(GameNotWaitingError):
    pass


class NotEnoughPlayersError(GameError):
    pass


class PlayerNotFoundError(GameError):
    pass


class PlayerAlreadyInGameError(GameError):
    pass


class NotYourTurnError(GameError):
    pass


class WrongRoundStatusError(GameError):
    pass


class InvalidWordError(GameError):
    pass


class DictionaryCheckError(InvalidWordError):
    def __init__(self, message: str, time_remaining_ms: int) -> None:
        super().__init__(message)
        self.time_remaining_ms = time_remaining_ms


class SystemConcededError(GameError):
    pass


class AlreadyVotedError(GameError):
    pass


class DuelInviteNotFoundError(GameError):
    pass


class DuelInviteExpiredError(GameError):
    pass


@dataclass
class GameStartResult:
    game_id: int
    chat_id: int
    player_ids: list[int]  # telegram_id всех участников
    first_round_id: int
    first_telegram_id: int  # кто ходит первым
    deadline_at: datetime


@dataclass
class WordSubmitResult:
    word_id: int
    word: str
    chat_id: int
    round_id: int
    vote_deadline_at: datetime
    # solo/duel only
    next_round_id: int | None = None
    next_telegram_id: int | None = None
    next_deadline_at: datetime | None = None


@dataclass
class VoteResult:
    voting_closed: bool
    accepted: bool | None  # None, если голосование ещё идёт
    word_id: int
    word: str
    chat_id: int
    round_id: int
    yes_count: int
    no_count: int
    # заполняются, только если voting_closed == True
    eliminated_telegram_id: int | None = None
    reason: str | None = None  # "vote_rejected"
    next_round_id: int | None = None
    next_telegram_id: int | None = None
    next_deadline_at: datetime | None = None
    game_finished: bool = False
    winner_telegram_id: int | None = None
    leaderboard: list[dict] = field(default_factory=list)
    round_number: int = 0
    last_word: str | None = None


@dataclass
class LobbyTimeoutResult:
    game_id: int
    chat_id: int
    started: bool
    # заполняется, только если started=True
    player_ids: list[int] = field(default_factory=list)
    first_round_id: int | None = None
    first_telegram_id: int | None = None
    deadline_at: datetime | None = None


@dataclass
class SoloWordSubmitResult:
    word_id: int
    word: str
    chat_id: int
    round_id: int
    # ответ системы
    system_word: str | None = None  # None, если система капитулировала
    game_finished: bool = False
    winner_telegram_id: int | None = None
    leaderboard: list[dict] = field(default_factory=list)
    next_round_id: int | None = None
    next_deadline_at: datetime | None = None


@dataclass
class DuelInviteResult:
    invite_id: int
    token: str
    game_id: int


@dataclass
class RoundTimeoutResult:
    game_id: int
    chat_id: int
    round_id: int
    round_number: int
    # None, когда слово принято по итогам частичного голосования
    eliminated_telegram_id: int | None = None
    game_finished: bool = False
    winner_telegram_id: int | None = None
    leaderboard: list[dict] = field(default_factory=list)
    next_round_id: int | None = None
    next_telegram_id: int | None = None
    next_deadline_at: datetime | None = None
    # заполняются при таймауте в фазе voting
    accepted: bool | None = None
    word_id: int | None = None
    word: str | None = None
    yes_count: int = 0
    no_count: int = 0
    last_word: str | None = None
