from dataclasses import field
from typing import ClassVar

from marshmallow import EXCLUDE, Schema
from marshmallow_dataclass import dataclass


@dataclass
class MessageFrom:
    id: int
    first_name: str
    username: str | None

    Schema: ClassVar[type[Schema]] = Schema

    class Meta:
        unknown = EXCLUDE


@dataclass
class Chat:
    id: int
    type_: str = field(metadata={"data_key": "type"})
    first_name: str | None = None
    username: str | None = None
    title: str | None = None

    Schema: ClassVar[type[Schema]] = Schema

    class Meta:
        unknown = EXCLUDE


@dataclass
class MessageEntity:
    type_: str = field(metadata={"data_key": "type"})

    class Meta:
        unknown = EXCLUDE


@dataclass
class Message:
    message_id: int
    from_: MessageFrom = field(metadata={"data_key": "from"})
    chat: Chat
    date: int
    text: str | None = None
    entities: list[MessageEntity] | None = None

    Schema: ClassVar[type[Schema]] = Schema

    class Meta:
        unknown = EXCLUDE


@dataclass
class CallbackQuery:
    callback_id: int = field(metadata={"data_key": "id"})
    from_: MessageFrom = field(metadata={"data_key": "from"})
    chat_instance: int
    data: str
    message: Message | None = None

    Schema: ClassVar[type[Schema]] = Schema

    class Meta:
        unknown = EXCLUDE


@dataclass
class UpdateObject:
    update_id: int
    message: Message | None = None
    my_chat_member: dict | None = None
    edited_message: dict | None = None
    channel_post: dict | None = None
    inline_query: dict | None = None
    callback_query: CallbackQuery | None = None

    class Meta:
        unknown = EXCLUDE


@dataclass
class GetUpdatesResponse:
    ok: bool
    result: list[UpdateObject] = field(default_factory=list)

    Schema: ClassVar[type[Schema]] = Schema

    class Meta:
        unknown = EXCLUDE


@dataclass
class SendMessageResponse:
    ok: bool
    result: Message

    Schema: ClassVar[type[Schema]] = Schema

    class Meta:
        unknown = EXCLUDE


@dataclass
class EditMessageResponse:
    ok: bool
    result: Message

    Schema: ClassVar[type[Schema]] = Schema

    class Meta:
        unknown = EXCLUDE


@dataclass
class AnswerCallbackResponse:
    ok: bool
    result: bool

    Schema: ClassVar[type[Schema]] = Schema

    class Meta:
        unknown = EXCLUDE
