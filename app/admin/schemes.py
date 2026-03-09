from marshmallow import Schema, fields, validate

from app.web.schemes import ErrorResponseSchema, OkResponseSchema


class AdminRequestSchema(Schema):
    email = fields.Str(
        required=True,
        validate=validate.Email(),
    )
    password = fields.Str(
        required=True,
        load_only=True,
        validate=validate.Length(min=8),
    )


class AdminSchema(Schema):
    admin_id = fields.Int()
    email = fields.Email()


class AdminResponseSchema(OkResponseSchema):
    data = fields.Nested(AdminSchema)


class AdminErrorResponseSchema(ErrorResponseSchema):
    pass
