import enum
from datetime import datetime
from hashlib import sha256

from aiohttp_session import Session
from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.store.database.sqlalchemy_base import BaseModel


class StatusEnum(enum.Enum):
    waiting = "waiting"
    answering = "answering"
    voting = "voting"
    paused = "paused"
    finished = "finished"


class GameModeEnum(enum.Enum):
    group = "group"
    solo = "solo"
    duel = "duel"


class ChatTypeEnum(enum.Enum):
    private = "private"
    group = "group"
    supergroup = "supergroup"


class VoteEnum(enum.Enum):
    pending = "pending"
    accepted = "accepted"
    rejected = "rejected"


class RoundEnum(enum.Enum):
    waiting_word = "waiting_word"
    voting = "voting"
    timeout = "timeout"
    done = "done"


class AdminModel(BaseModel):
    __tablename__ = "admin"

    admin_id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )
    email: Mapped[str] = mapped_column(
        String,
        index=True,
        unique=True,
    )
    password: Mapped[str | None] = mapped_column(String)

    def is_password_valid(self, password: str) -> bool:
        return self.password == sha256(password.encode()).hexdigest()

    @classmethod
    def from_session(cls, session: Session):
        return cls(
            admin_id=session["admin"]["admin_id"],
            email=session["admin"]["email"],
        )


class Chat(BaseModel):
    __tablename__ = "chat"

    chat_id: Mapped[int] = mapped_column(
        BigInteger,
        primary_key=True,
        autoincrement=False,
    )
    type: Mapped[ChatTypeEnum] = mapped_column(
        nullable=False,
    )

    users: Mapped[list["TgUser"]] = relationship(back_populates="chat")
    games: Mapped[list["Game"]] = relationship(back_populates="chat")
    rule: Mapped["Rule | None"] = relationship(back_populates="chat")


class TgUser(BaseModel):
    __tablename__ = "tg_user"

    user_id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )
    telegram_id: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
    )
    username: Mapped[str | None] = mapped_column(
        String(64),
    )
    firstname: Mapped[str] = mapped_column(
        String(128),
        nullable=False,
    )
    chat_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("chat.chat_id", ondelete="CASCADE"),
        nullable=False,
    )

    chat: Mapped["Chat"] = relationship(back_populates="users")
    players: Mapped[list["Player"]] = relationship(back_populates="user")

    __table_args__ = (
        UniqueConstraint("telegram_id", "chat_id", name="uq_tg_user_per_chat"),
        Index("ix_tg_user_telegram_chat", "telegram_id", "chat_id"),
    )


class Game(BaseModel):
    __tablename__ = "game"

    game_id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )
    chat_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("chat.chat_id", ondelete="CASCADE"),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=text("NOW()"),
        nullable=False,
    )
    status: Mapped[StatusEnum] = mapped_column(
        nullable=False,
        default=StatusEnum.waiting,
    )
    winner_player_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey(
            "player.player_id",
            ondelete="SET NULL",
            use_alter=True,
            name="fk_game_winner_player",
        ),
        nullable=True,
    )

    mode: Mapped[GameModeEnum] = mapped_column(
        nullable=False,
        default=GameModeEnum.group,
        server_default=text("'group'"),
    )

    chat: Mapped["Chat"] = relationship(back_populates="games")
    players: Mapped[list["Player"]] = relationship(
        back_populates="game", foreign_keys="[Player.game_id]"
    )
    rounds: Mapped[list["Round"]] = relationship(back_populates="game")
    winner: Mapped["Player | None"] = relationship(
        foreign_keys=[winner_player_id]
    )
    duel_invites: Mapped[list["DuelInvite"]] = relationship(back_populates="game")

    __table_args__ = (Index("ix_game_chat_status", "chat_id", "status"),)


class Player(BaseModel):
    __tablename__ = "player"

    player_id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )
    game_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("game.game_id", ondelete="CASCADE"),
        nullable=False,
    )
    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("tg_user.user_id", ondelete="CASCADE"),
        nullable=False,
    )
    turn_order: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
    )
    eliminated_round_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey(
            "round.round_id",
            ondelete="SET NULL",
            use_alter=True,
            name="fk_player_eliminated_round",
        ),
        nullable=True,
    )

    game: Mapped["Game"] = relationship(
        back_populates="players", foreign_keys=[game_id]
    )
    user: Mapped["TgUser"] = relationship(back_populates="players")
    words: Mapped[list["Word"]] = relationship(back_populates="player")
    votes: Mapped[list["Vote"]] = relationship(back_populates="player")
    rounds: Mapped[list["Round"]] = relationship(
        back_populates="current_player", foreign_keys="Round.current_player_id"
    )
    eliminated_round: Mapped["Round | None"] = relationship(
        foreign_keys=[eliminated_round_id]
    )

    __table_args__ = (
        UniqueConstraint("game_id", "turn_order", name="uq_player_turn_order"),
        UniqueConstraint("game_id", "user_id", name="uq_player_per_game"),
        CheckConstraint(
            "(is_active = TRUE  AND eliminated_round_id IS NULL) OR "
            "(is_active = FALSE AND eliminated_round_id IS NOT NULL)",
            name="ck_player_elimination_consistency",
        ),
        Index("ix_player_game_active", "game_id", "is_active"),
        Index("ix_player_user", "user_id"),
    )


class Word(BaseModel):
    __tablename__ = "word"

    word_id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )
    player_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("player.player_id", ondelete="CASCADE"),
        nullable=False,
    )
    word: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )
    submitted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=text("NOW()"),
        nullable=False,
    )
    response_time_ms: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )
    vote_result: Mapped[VoteEnum] = mapped_column(
        nullable=False,
        default=VoteEnum.pending,
    )

    player: Mapped["Player"] = relationship(back_populates="words")
    votes: Mapped[list["Vote"]] = relationship(back_populates="word")
    round: Mapped["Round | None"] = relationship(back_populates="word")

    __table_args__ = (
        CheckConstraint(
            "response_time_ms > 0", name="ck_word_response_time_positive"
        ),
        Index("ix_word_player", "player_id"),
    )


class Vote(BaseModel):
    __tablename__ = "vote"

    vote_id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )
    word_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("word.word_id", ondelete="CASCADE"),
        nullable=False,
    )
    player_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("player.player_id", ondelete="CASCADE"),
        nullable=False,
    )
    vote: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
    )
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=text("NOW()"),
        nullable=False,
    )
    deadline_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    word: Mapped["Word"] = relationship(back_populates="votes")
    player: Mapped["Player"] = relationship(back_populates="votes")

    __table_args__ = (
        UniqueConstraint(
            "word_id", "player_id", name="uq_vote_per_word_player"
        ),
        Index("ix_vote_word", "word_id"),
    )


class Round(BaseModel):
    __tablename__ = "round"

    round_id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )
    game_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("game.game_id", ondelete="CASCADE"),
        nullable=False,
    )
    current_player_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("player.player_id", ondelete="CASCADE"),
        nullable=False,
    )
    word_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("word.word_id", ondelete="SET NULL"),
        nullable=True,
    )
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=text("NOW()"),
        nullable=False,
    )
    deadline_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )
    status: Mapped[RoundEnum] = mapped_column(
        nullable=False,
        default=RoundEnum.waiting_word,
    )

    game: Mapped["Game"] = relationship(back_populates="rounds")
    current_player: Mapped["Player"] = relationship(
        back_populates="rounds", foreign_keys=[current_player_id]
    )
    word: Mapped["Word | None"] = relationship(back_populates="round")

    __table_args__ = (
        CheckConstraint(
            "deadline_at > started_at", name="ck_round_deadline_after_start"
        ),
        Index("ix_round_game_status", "game_id", "status"),
        Index("ix_round_deadline", "deadline_at"),
    )


class Rule(BaseModel):
    __tablename__ = "rule"

    rule_id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )
    chat_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("chat.chat_id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    answer_delay: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=30,
    )
    vote_delay: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=20,
    )
    vote_threshold: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        default=0.5,
    )
    rules: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        server_default=text("'{}'"),
    )

    chat: Mapped["Chat"] = relationship(back_populates="rule")

    __table_args__ = (
        CheckConstraint(
            "vote_threshold > 0 AND vote_threshold <= 1",
            name="ck_rule_vote_threshold",
        ),
        CheckConstraint("answer_delay > 0", name="ck_rule_answer_delay"),
        CheckConstraint("vote_delay > 0", name="ck_rule_vote_delay"),
        Index("ix_rule_rules_gin", "rules", postgresql_using="gin"),
    )


class DuelInvite(BaseModel):
    __tablename__ = "duel_invite"

    invite_id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )
    token: Mapped[str] = mapped_column(
        UUID(as_uuid=False),
        nullable=False,
        unique=True,
        server_default=text("gen_random_uuid()"),
    )
    game_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("game.game_id", ondelete="CASCADE"),
        nullable=False,
    )
    inviter_telegram_id: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
    )
    invitee_telegram_id: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
    )
    status: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        server_default=text("'pending'"),
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=text("NOW()"),
        nullable=False,
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    mode: Mapped[GameModeEnum] = mapped_column(
        nullable=False,
        default=GameModeEnum.duel,
        server_default=text("'duel'"),
    )

    game: Mapped["Game"] = relationship(back_populates="duel_invites")

    __table_args__ = (
        Index("ix_duel_invite_token", "token"),
        Index("ix_duel_invite_game", "game_id"),
    )
