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
        """Создатель - единственный игрок, минимум 2."""
        game_id = await create_game(store)
        with pytest.raises(NotEnoughPlayersError):
            await start(store, game_id)

    async def test_raises_game_not_found(self, store: Store):
        with pytest.raises(GameNotFoundError):
            await store.game.start_game(game_id=9999, telegram_id=USER_1_TID)

    async def test_raises_game_not_waiting(self, store: Store):
        """Игра уже запущена - повторный старт невозможен."""
        game_id, _ = await setup_2p(store)
        with pytest.raises(GameNotWaitingError):
            await start(store, game_id)

    async def test_raises_if_not_a_player(self, store: Store):
        """
        Пользователь не в игре не может её запустить.
        USER_3_TID не присоединялся - должен получить PlayerNotFoundError.
        """
        game_id = await create_game(store)
        await join(store, game_id, USER_2_TID, "Bob")
        with pytest.raises(PlayerNotFoundError):
            await store.game.start_game(
                game_id=game_id, telegram_id=USER_3_TID
            )

    async def test_all_players_included_in_result(self, store: Store):
        """Все четыре игрока присутствуют в player_ids."""
        game_id, result = await setup_4p(store)
        assert set(result.player_ids) == {
            USER_1_TID, USER_2_TID, USER_3_TID, USER_4_TID
        }

    async def test_first_round_deadline_is_in_future(self, store: Store):
        """deadline_at первого раунда должен быть в будущем."""
        from datetime import datetime, timezone
        game_id, result = await setup_2p(store)
        assert result.deadline_at > datetime.now(tz=timezone.utc)

    async def test_first_round_created_for_correct_player(
        self, store: Store
    ):
        """
        first_round_id соответствует раунду с first_telegram_id в качестве
        текущего игрока - recover_active_games должен вернуть именно его.
        """
        game_id, result = await setup_2p(store)
        games = await store.game.recover_active_games()
        assert len(games) == 1
        g = games[0]
        assert g["round_id"] == result.first_round_id
        assert g["current_player_id"] is not None

    async def test_raises_game_not_waiting_after_finished(
        self, store: Store
    ):
        """Завершённую игру нельзя запустить повторно."""
        game_id, start_result = await setup_2p(store)
        await store.game.handle_round_timeout(start_result.first_round_id)
        with pytest.raises(GameNotWaitingError):
            await start(store, game_id)
