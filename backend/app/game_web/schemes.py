from marshmallow import Schema, fields, validate


class GameCreateRequestSchema(Schema):
    chat_id = fields.Int(required=True)
    chat_type = fields.Str(
        required=True,
        validate=validate.OneOf(["private", "group", "supergroup"]),
    )
    telegram_id = fields.Int(required=True)
    username = fields.Str(load_default=None, allow_none=True)
    firstname = fields.Str(required=True)


class GameJoinRequestSchema(Schema):
    chat_id = fields.Int(required=True)
    telegram_id = fields.Int(required=True)
    username = fields.Str(load_default=None, allow_none=True)
    firstname = fields.Str(required=True)


class GameStartRequestSchema(Schema):
    telegram_id = fields.Int(required=True)


class GameStopRequestSchema(Schema):
    telegram_id = fields.Int(required=True)


class WordSubmitRequestSchema(Schema):
    telegram_id = fields.Int(required=True)
    word = fields.Str(required=True, validate=validate.Length(min=1, max=100))
    response_time_ms = fields.Int(required=True, validate=validate.Range(min=1))


class VoteRequestSchema(Schema):
    telegram_id = fields.Int(required=True)
    word_id = fields.Int(required=True)
    vote = fields.Bool(required=True)


class RuleUpdateRequestSchema(Schema):
    answer_delay = fields.Int(required=True, validate=validate.Range(min=1))
    vote_delay = fields.Int(required=True, validate=validate.Range(min=1))
    vote_threshold = fields.Float(
        required=True, validate=validate.Range(min=0.001, max=1.0)
    )
