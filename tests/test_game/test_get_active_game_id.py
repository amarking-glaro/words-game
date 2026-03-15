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
