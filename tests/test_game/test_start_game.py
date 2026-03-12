from tests.test_game import *


class TestStartGame:
    async def test_returns_start_result(self, store: Store):
        game_id = await create_game(store)
        await join(store, game_id, USER_2_TID, "Bob")
        result = await start(store, game_id)

        assert result.game_id == game_id
        assert result.chat_id == CHAT_ID
        assert set(result.player_ids) == {USER_1_TID, USER_2_TID}
        assert result.first_telegram_id in {USER_1_TID, USER_2_TID}
        assert result.first_round_id is not None
        assert result.deadline_at is not None

    async def test_raises_not_enough_players(self, store: Store):
        # создатель — единственный игрок, минимум 2
        game_id = await create_game(store)
        with pytest.raises(NotEnoughPlayersError):
            await start(store, game_id)

    async def test_raises_game_not_found(self, store: Store):
        with pytest.raises(GameNotFoundError):
            await store.game.start_game(game_id=9999, telegram_id=USER_1_TID)

    async def test_raises_game_not_waiting(self, store: Store):
        game_id, _ = await setup_2p(store)
        with pytest.raises(GameNotWaitingError):
            await start(store, game_id)  # игра уже запущена
