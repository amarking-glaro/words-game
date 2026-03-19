from __future__ import annotations

import json
from dataclasses import asdict, dataclass, fields
from enum import Enum
from typing import Any


class IncomingKey(str, Enum):
    GAME_CREATE = "game.create"
    GAME_JOIN = "game.join"
    GAME_START = "game.start"
    GAME_STOP = "game.stop"
    ROUND_WORD_SUBMIT = "round.word_submit"
    ROUND_VOTE = "round.vote"


class OutgoingKey(str, Enum):
    GAME_STARTED = "game.started"
    GAME_FINISHED = "game.finished"
    GAME_STOPPED = "game.stopped"
    GAME_CANCELLED = "game.cancelled"
    ROUND_STARTED = "round.started"
    WORD_SUBMIT_RESULT = "word.submit_result"
    ROUND_RESULT = "round.result"
    PLAYER_JOINED = "player.joined"
    ERROR = "error"
    DUEL_INVITE_SENT = "duel.invite_sent"
    DUEL_INVITE_FAILED = "duel.invite_failed"


@dataclass
class BaseMessage:
    def to_json(self) -> str:
        return json.dumps(asdict(self), ensure_ascii=False)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> BaseMessage:
        attrs = {f.name for f in fields(cls)}
        return cls(**{k: v for k, v in data.items() if k in attrs})


@dataclass
class GameCreateCommand(BaseMessage):
    chat_id: int
    chat_type: str  # "private" | "group" | "supergroup"
    created_by: int  # telegram_id
    username: str | None
    firstname: str


@dataclass
class GameJoinCommand(BaseMessage):
    game_id: int
    chat_id: int
    telegram_id: int
    username: str | None
    firstname: str


@dataclass
class GameStartCommand(BaseMessage):
    game_id: int
    chat_id: int
    telegram_id: int  # инициатор старта


@dataclass
class GameStopCommand(BaseMessage):
    chat_id: int
    telegram_id: int  # инициатор остановки


@dataclass
class WordSubmitCommand(BaseMessage):
    game_id: int
    chat_id: int
    telegram_id: int
    word: str
    response_time_ms: int


@dataclass
class VoteCommand(BaseMessage):
    game_id: int
    chat_id: int
    word_id: int
    telegram_id: int
    vote: bool


# Outgoing events


@dataclass
class GameStartedEvent(BaseMessage):
    game_id: int
    chat_id: int
    player_ids: list[int]  # telegram_id всех участников на момент старта


@dataclass
class GameFinishedEvent(BaseMessage):
    game_id: int
    chat_id: int
    winner_telegram_id: int
    leaderboard: list[dict[str, Any]]


@dataclass
class GameStoppedEvent(BaseMessage):
    game_id: int
    chat_id: int
    stopped_by_telegram_id: int


@dataclass
class GameCancelledEvent(BaseMessage):
    game_id: int
    chat_id: int
    reason: str  # "not_enough_players"


@dataclass
class RoundStartedEvent(BaseMessage):
    game_id: int
    chat_id: int
    round_id: int
    current_telegram_id: int
    last_word: str | None  # None в первом раунде или после таймаута
    deadline_at: str


@dataclass
class WordSubmitResultEvent(BaseMessage):
    game_id: int
    chat_id: int
    round_id: int
    word_id: int
    word: str
    author_telegram_id: int
    vote_deadline_at: str


@dataclass
class RoundResultEvent(BaseMessage):
    game_id: int
    chat_id: int
    round_id: int
    word_id: int | None  # None при таймауте (слово не было предложено)
    word: str | None  # None при таймауте

    # Итог голосования: True/False - результат,
    # None - таймаут (голосования не было)
    accepted: bool | None

    # Статистика голосования (0/0 при таймауте)
    yes_count: int
    no_count: int

    # Выбывание: заполнено, если accepted=False или reason="timeout"
    eliminated_telegram_id: int | None
    reason: str | None  # "vote_rejected" | "timeout" | None

    round_number: int  # порядковый номер завершённого раунда

    # Следующий раунд: заполнено, если game_finished=False
    game_finished: bool
    next_round_id: int | None
    next_telegram_id: int | None  # кто ходит следующим
    next_deadline_at: str | None

    # Итог игры: заполнено, если game_finished=True
    winner_telegram_id: int | None
    leaderboard: list[dict[str, Any]]


@dataclass
class PlayerJoinedEvent(BaseMessage):
    game_id: int
    chat_id: int
    telegram_id: int
    firstname: str


@dataclass
class ErrorEvent(BaseMessage):
    chat_id: int
    telegram_id: int | None
    original_key: str
    error_code: str
    error_message: str


@dataclass
class DuelInviteSentEvent(BaseMessage):
    game_id: int
    inviter_telegram_id: int
    invitee_telegram_id: int
    invitee_personal_chat_id: int
    inviter_firstname: str
    token: str


@dataclass
class DuelInviteFailedEvent(BaseMessage):
    game_id: int
    inviter_telegram_id: int
    inviter_chat_id: int
    invitee_telegram_id: int


INCOMING_SCHEMA: dict[str, type[BaseMessage]] = {
    IncomingKey.GAME_CREATE: GameCreateCommand,
    IncomingKey.GAME_JOIN: GameJoinCommand,
    IncomingKey.GAME_START: GameStartCommand,
    IncomingKey.GAME_STOP: GameStopCommand,
    IncomingKey.ROUND_WORD_SUBMIT: WordSubmitCommand,
    IncomingKey.ROUND_VOTE: VoteCommand,
}


def deserialize_incoming(routing_key: str, body: bytes) -> BaseMessage | None:
    schema = INCOMING_SCHEMA.get(routing_key)
    if schema is None:
        return None
    return schema.from_dict(json.loads(body))
