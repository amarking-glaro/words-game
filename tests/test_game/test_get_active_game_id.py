from tests.test_game import *


class TestGetActiveGameId:
    async def test_returns_game_id_for_active_game(self, store: Store):
        game_id = await create_game(store)
        assert await store.game.get_active_game_id(CHAT_ID) == game_id

    async def test_returns_none_when_no_game(self, store: Store):
        assert await store.game.get_active_game_id(CHAT_ID) is None

    async def test_returns_none_after_game_finished(self, store: Store):
        _, start = await setup_2p(store)
        await store.game.handle_round_timeout(start.first_round_id)
        assert await store.game.get_active_game_id(CHAT_ID) is None

    async def test_returns_game_id_while_game_is_answering(
        self, store: Store
    ):
        """Игра в статусе answering (запущена) - всё ещё активна."""
        game_id, _ = await setup_2p(store)
        assert await store.game.get_active_game_id(CHAT_ID) == game_id

    async def test_returns_none_for_different_chat(self, store: Store):
        """Активная игра в одном чате не видна из другого."""
        await create_game(store)
        assert await store.game.get_active_game_id(CHAT_ID + 1) is None

    async def test_returns_new_game_id_after_previous_finished(
        self, store: Store
    ):
        """
        После завершения игры можно создать новую -
        get_active_game_id возвращает id новой игры, не старой.
        """
        _, start = await setup_2p(store)
        await store.game.handle_round_timeout(start.first_round_id)

        new_game_id, _ = await store.game.create_game(
            chat_id=CHAT_ID,
            chat_type=CHAT_TYPE,
            telegram_id=USER_1_TID,
            username="alice",
            firstname="Alice",
        )
        result = await store.game.get_active_game_id(CHAT_ID)
        assert result == new_game_id
