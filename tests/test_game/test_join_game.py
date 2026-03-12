from tests.test_game import *


class TestJoinGame:
    async def test_returns_telegram_id(self, store: Store):
        game_id = await create_game(store)
        tg_id = await store.game.join_game(
            game_id=game_id,
            chat_id=CHAT_ID,
            telegram_id=USER_2_TID,
            username="bob",
            firstname="Bob",
        )
        assert tg_id == USER_2_TID

    async def test_raises_game_not_found(self, store: Store):
        with pytest.raises(GameNotFoundError):
            await join(store, game_id=9999, tid=USER_2_TID, name="Bob")

    async def test_raises_game_not_waiting(self, store: Store):
        # после start_game игра переходит в answering — присоединиться нельзя
        game_id, _ = await setup_2p(store)
        with pytest.raises(GameNotWaitingError):
            await join(store, game_id, USER_3_TID, "Carol")

    async def test_raises_player_already_in_game(self, store: Store):
        game_id = await create_game(store)
        with pytest.raises(PlayerAlreadyInGameError):
            # USER_1_TID уже добавлен как создатель при create_game
            await join(store, game_id, USER_1_TID, "Alice")
