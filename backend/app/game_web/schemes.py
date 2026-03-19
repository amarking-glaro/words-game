from marshmallow import Schema, fields, validate

# схемы для аксессора

class RuleSchema(Schema):
    rule_id = fields.Int()
    chat_id = fields.Int()
    answer_delay = fields.Int()
    vote_delay = fields.Int()
    vote_threshold = fields.Float()
    rules = fields.Dict(allow_none=True)


class ChatSchema(Schema):
    chat_id = fields.Int()
    type = fields.Function(lambda obj: obj.type.value)
    rule = fields.Nested(RuleSchema, allow_none=True)


class TgUserSchema(Schema):
    telegram_id = fields.Int()
    username = fields.Str(allow_none=True)
    firstname = fields.Str()


class PlayerSchema(Schema):
    player_id = fields.Int()
    turn_order = fields.Int()
    is_active = fields.Bool()
    telegram_id = fields.Function(lambda obj: obj.user.telegram_id)
    username = fields.Function(lambda obj: obj.user.username)
    firstname = fields.Function(lambda obj: obj.user.firstname)


class VoteSchema(Schema):
    vote_id = fields.Int()
    player_id = fields.Int()
    vote = fields.Bool()


class WordSchema(Schema):
    word_id = fields.Int()
    word = fields.Str()
    vote_result = fields.Function(lambda obj: obj.vote_result.value)
    submitted_at = fields.Function(lambda obj: obj.submitted_at.isoformat())
    response_time_ms = fields.Int(allow_none=True)
    votes = fields.List(fields.Nested(VoteSchema))


class RoundSchema(Schema):
    round_id = fields.Int()
    status = fields.Function(lambda obj: obj.status.value)
    started_at = fields.Function(lambda obj: obj.started_at.isoformat())
    deadline_at = fields.Function(lambda obj: obj.deadline_at.isoformat())
    current_player_id = fields.Int()
    word = fields.Nested(WordSchema, allow_none=True)


class GameListItemSchema(Schema):
    game_id = fields.Int()
    chat_id = fields.Int()
    created_at = fields.Function(lambda obj: obj.created_at.isoformat())
    status = fields.Function(lambda obj: obj.status.value)
    mode = fields.Function(lambda obj: obj.mode.value)
    winner_player_id = fields.Int(allow_none=True)
    player_count = fields.Function(lambda obj: len(obj.players))


class GameDetailSchema(Schema):
    game_id = fields.Int()
    chat_id = fields.Int()
    created_at = fields.Function(lambda obj: obj.created_at.isoformat())
    status = fields.Function(lambda obj: obj.status.value)
    mode = fields.Function(lambda obj: obj.mode.value)
    winner_player_id = fields.Int(allow_none=True)
    players = fields.List(fields.Nested(PlayerSchema))
    rounds = fields.List(fields.Nested(RoundSchema))

# response schemes

class GameCreateResponseSchema(Schema):
    game_id = fields.Int()
    chat_id = fields.Int()
    telegram_id = fields.Int()


class GameJoinResponseSchema(Schema):
    game_id = fields.Int()
    chat_id = fields.Int()
    telegram_id = fields.Int()


class GameStartResponseSchema(Schema):
    game_id = fields.Int()
    chat_id = fields.Int()
    player_ids = fields.List(fields.Int())
    first_round_id = fields.Int()
    first_telegram_id = fields.Int()
    deadline_at = fields.Function(lambda obj: obj.deadline_at.isoformat())


class GameStopResponseSchema(Schema):
    game_id = fields.Int()
    chat_id = fields.Int()
    stopped_by_telegram_id = fields.Int()


class WordSubmitResponseSchema(Schema):
    word_id = fields.Int()
    word = fields.Str()
    round_id = fields.Int()
    vote_deadline_at = fields.Function(
        lambda obj: obj.vote_deadline_at.isoformat()
    )


class WordSubmitInvalidResponseSchema(Schema):
    status = fields.Str()
    time_remaining_ms = fields.Int()


class SoloWordSubmitResponseSchema(Schema):
    word_id = fields.Int()
    word = fields.Str()
    round_id = fields.Int()
    system_word = fields.Str(allow_none=True)
    game_finished = fields.Bool()
    winner_telegram_id = fields.Int(allow_none=True)
    leaderboard = fields.List(fields.Dict())
    next_round_id = fields.Int(allow_none=True)
    next_deadline_at = fields.Function(
        lambda obj: obj.next_deadline_at.isoformat()
        if obj.next_deadline_at
        else None
    )


class VoteResponseSchema(Schema):
    voting_closed = fields.Bool()
    accepted = fields.Bool(allow_none=True)
    word_id = fields.Int()
    word = fields.Str()
    round_id = fields.Int()
    yes_count = fields.Int()
    no_count = fields.Int()
    eliminated_telegram_id = fields.Int(allow_none=True)
    reason = fields.Str(allow_none=True)
    round_number = fields.Int()
    game_finished = fields.Bool()
    next_round_id = fields.Int(allow_none=True)
    next_telegram_id = fields.Int(allow_none=True)
    next_deadline_at = fields.Function(
        lambda obj: obj.next_deadline_at.isoformat()
        if obj.next_deadline_at
        else None
    )
    winner_telegram_id = fields.Int(allow_none=True)
    leaderboard = fields.List(fields.Dict())


class LeaderboardEntrySchema(Schema):
    telegram_id = fields.Int()
    firstname = fields.Str()
    username = fields.Str(allow_none=True)
    games = fields.Int()
    wins = fields.Int()
    win_rate = fields.Float()
    avg_word_len = fields.Float()
    total_words = fields.Int()


class DuelInviteResponseSchema(Schema):
    invite_id = fields.Int()
    token = fields.Str()
    game_id = fields.Int()


# request schemes

class GameCreateRequestSchema(Schema):
    chat_id = fields.Int(required=True)
    chat_type = fields.Str(
        required=True,
        validate=validate.OneOf(["private", "group", "supergroup"]),
    )
    mode = fields.Str(
        load_default="group",
        validate=validate.OneOf(["group", "solo", "duel"]),
    )
    language = fields.Str(
        load_default="ru",
        validate=validate.OneOf(["ru", "en", "es", "pt"]),
    )
    time_decrement = fields.Int(load_default=0, validate=validate.Range(min=0))


class GameJoinRequestSchema(Schema):
    chat_id = fields.Int(required=True)


class WordSubmitRequestSchema(Schema):
    word = fields.Str(required=True, validate=validate.Length(min=1, max=100))
    response_time_ms = fields.Int(required=True, validate=validate.Range(min=1))


class VoteRequestSchema(Schema):
    word_id = fields.Int(required=True)
    vote = fields.Bool(required=True)


class RuleUpdateRequestSchema(Schema):
    answer_delay = fields.Int(required=True, validate=validate.Range(min=1))
    vote_delay = fields.Int(required=True, validate=validate.Range(min=1))
    vote_threshold = fields.Float(
        required=True, validate=validate.Range(min=0.001, max=1.0)
    )
    language = fields.Str(
        load_default=None,
        validate=validate.OneOf(["ru", "en", "es", "pt"]),
        allow_none=True,
    )
    time_decrement = fields.Int(
        load_default=None, validate=validate.Range(min=0), allow_none=True
    )


class DuelInviteRequestSchema(Schema):
    invitee_telegram_id = fields.Int(load_default=None, allow_none=True)
    invitee_username = fields.Str(load_default=None, allow_none=True)
    game_id = fields.Int(required=True)
