from tests.test_game import *


class TestAutoStartGame:

    # успешные сценарии

    async def test_returns_start_result_with_correct_fields(
        self, store: Store
    ):
        """Возвращает GameStartResult со всеми заполненными полями."""
        game_id = await create_game(store)
        await join(store, game_id, USER_2_TID, "Bob")

        result = await store.game.auto_start_game(game_id)

        assert result is not None
        assert result.game_id == game_id
        assert result.chat_id == CHAT_ID
        assert set(result.player_ids) == {USER_1_TID, USER_2_TID}
        assert result.first_telegram_id in {USER_1_TID, USER_2_TID}
        assert result.first_round_id is not None
        assert result.deadline_at is not None

    async def test_game_transitions_to_answering(self, store: Store):
        """После автостарта игра становится активной (answering)."""
        game_id = await create_game(store)
        await join(store, game_id, USER_2_TID, "Bob")

        await store.game.auto_start_game(game_id)

        assert await store.game.get_active_game_id(CHAT_ID) == game_id

    async def test_first_round_created_and_visible(self, store: Store):
        """Первый раунд виден в recover_active_games после автостарта."""
        game_id = await create_game(store)
        await join(store, game_id, USER_2_TID, "Bob")

        result = await store.game.auto_start_game(game_id)

        games = await store.game.recover_active_games()
        assert len(games) == 1
        assert games[0]["round_id"] == result.first_round_id

    async def test_deadline_at_is_in_future(self, store: Store):
        """deadline_at первого раунда в будущем."""
        from datetime import datetime, timezone
        game_id = await create_game(store)
        await join(store, game_id, USER_2_TID, "Bob")

        result = await store.game.auto_start_game(game_id)

        assert result.deadline_at > datetime.now(tz=timezone.utc)

    async def test_four_players_all_in_result(self, store: Store):
        """Все четыре игрока присутствуют в player_ids."""
        game_id = await create_game(store)
        await join(store, game_id, USER_2_TID, "Bob")
        await join(store, game_id, USER_3_TID, "Carol")
        await join(store, game_id, USER_4_TID, "Dan")

        result = await store.game.auto_start_game(game_id)

        assert result is not None
        assert set(result.player_ids) == {
            USER_1_TID, USER_2_TID, USER_3_TID, USER_4_TID
        }

    # граничные случаи

    async def test_returns_none_if_game_already_started(self, store: Store):
        """
        Игра уже в статусе answering - auto_start_game возвращает None
        без изменений.
        """
        game_id, _ = await setup_2p(store)

        result = await store.game.auto_start_game(game_id)

        assert result is None

    async def test_returns_none_if_game_finished(self, store: Store):
        """Завершённая игра - возвращает None."""
        game_id, start = await setup_2p(store)
        await store.game.handle_round_timeout(start.first_round_id)

        result = await store.game.auto_start_game(game_id)

        assert result is None

    async def test_returns_none_if_game_not_found(self, store: Store):
        """Несуществующий game_id - возвращает None, не бросает исключение."""
        result = await store.game.auto_start_game(game_id=9999)
        assert result is None

    async def test_returns_none_when_not_enough_players(self, store: Store):
        """
        Только создатель (1 игрок < минимум 2) - auto_start_game
        возвращает None и не меняет статус игры.
        """
        game_id = await create_game(store)

        result = await store.game.auto_start_game(game_id)

        assert result is None
        # игра осталась в waiting
        assert await store.game.get_active_game_id(CHAT_ID) == game_id

    async def test_second_call_returns_none(self, store: Store):
        """
        Повторный вызов после успешного старта возвращает None -
        статус уже не waiting.
        """
        game_id = await create_game(store)
        await join(store, game_id, USER_2_TID, "Bob")

        await store.game.auto_start_game(game_id)
        result = await store.game.auto_start_game(game_id)

        assert result is None
