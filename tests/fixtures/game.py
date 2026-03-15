import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.store.database.models import Chat, ChatTypeEnum, TgUser


@pytest.fixture
async def chat_321(
    db_sessionmaker: async_sessionmaker[AsyncSession],
) -> Chat:
    """Базовый чат — нужен как FK для TgUser."""
    chat = Chat(chat_id=321, type=ChatTypeEnum.group)
    async with db_sessionmaker() as session:
        async with session.begin():
            session.add(chat)
    return chat


@pytest.fixture
async def tg_user_1(
    db_sessionmaker: async_sessionmaker[AsyncSession],
    chat_321: Chat,
) -> TgUser:
    assert chat_321.chat_id
    user = TgUser(
        telegram_id=123456,
        chat_id=321,
        username="qwerty",
        firstname="kir",
    )
    async with db_sessionmaker() as session:
        async with session.begin():
            session.add(user)
    return user


@pytest.fixture
async def tg_user_2(
    db_sessionmaker: async_sessionmaker[AsyncSession],
    chat_321: Chat,
) -> TgUser:
    assert chat_321.chat_id
    user = TgUser(
        telegram_id=654321,
        chat_id=321,
        username="asdfgh",
        firstname="rik",
    )
    async with db_sessionmaker() as session:
        async with session.begin():
            session.add(user)
    return user
