from tests.test_game import *


class TestRecoverActiveGames:
    async def test_returns_active_game_with_round_info(self, store: Store):
        game_id, start = await setup_2p(store)
        games = await store.game.recover_active_games()

        assert len(games) == 1
        g = games[0]
        assert g["game_id"] == game_id
        assert g["round_id"] == start.first_round_id
        assert g["round_status"] == "waiting_word"
        assert g["deadline_at"] is not None

    async def test_empty_when_no_active_games(self, store: Store):
        assert await store.game.recover_active_games() == []

    async def test_excludes_finished_games(self, store: Store):
        _, start = await setup_2p(store)
        await store.game.handle_round_timeout(start.first_round_id)
        assert await store.game.recover_active_games() == []
