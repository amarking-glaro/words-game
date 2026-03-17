from app.store import Store
from app.store.game.accessor import GameStartResult

CHAT_ID = 100
CHAT_TYPE = "group"
USER_1_TID = 111
USER_2_TID = 222
USER_3_TID = 333
USER_4_TID = 444


async def create_game(store: Store) -> int:
    game_id, _ = await store.game.create_game(
        chat_id=CHAT_ID,
        chat_type=CHAT_TYPE,
        telegram_id=USER_1_TID,
        username="alice",
        firstname="Alice",
    )
    return game_id


async def join(store: Store, game_id: int, tid: int, name: str) -> None:
    await store.game.join_game(
        game_id=game_id,
        chat_id=CHAT_ID,
        telegram_id=tid,
        username=name.lower(),
        firstname=name,
    )


async def start(store: Store, game_id: int) -> GameStartResult:
    return await store.game.start_game(
        game_id=game_id,
        telegram_id=USER_1_TID,
    )


async def setup_2p(store: Store) -> tuple[int, GameStartResult]:
    """Создаёт игру, присоединяет 2 игроков и запускает игру"""
    game_id = await create_game(store)
    await join(store, game_id, USER_2_TID, "Bob")
    return game_id, await start(store, game_id)


async def setup_3p(store: Store) -> tuple[int, GameStartResult]:
    """Создаёт игру, присоединяет 3 игрока и запускает игру"""
    game_id = await create_game(store)
    await join(store, game_id, USER_2_TID, "Bob")
    await join(store, game_id, USER_3_TID, "Carol")
    return game_id, await start(store, game_id)


async def setup_4p(store: Store) -> tuple[int, GameStartResult]:
    """Создаёт игру, присоединяет 4 игрока и запускает игру"""
    game_id = await create_game(store)
    await join(store, game_id, USER_2_TID, "Bob")
    await join(store, game_id, USER_3_TID, "Carol")
    await join(store, game_id, USER_4_TID, "Dan")
    return game_id, await start(store, game_id)


def other(first_tid: int) -> int:
    """Возвращает второго игрока во второй игровой партии (USER_1 - USER_2)"""
    return USER_2_TID if first_tid == USER_1_TID else USER_1_TID


def others_3p(first_tid: int) -> list[int]:
    """Возвращает двух других игроков из тройки"""
    return [t for t in [USER_1_TID, USER_2_TID, USER_3_TID] if t != first_tid]


def others_4p(first_tid: int) -> list[int]:
    """Возвращает трёх других игроков из четвёрки"""
    return [
        t for t in [USER_1_TID, USER_2_TID, USER_3_TID, USER_4_TID]
        if t != first_tid
    ]
