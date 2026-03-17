from tests.test_game import *


class TestHandleLobbyTimeout:

    # автостарт

    async def test_starts_game_when_enough_players(self, store: Store):
        """
        2 игрока в лобби - таймаут запускает игру автоматически.
        started=True, первый раунд создан.
        """
        game_id = await create_game(store)
        await join(store, game_id, USER_2_TID, "Bob")

        result = await store.game.handle_lobby_timeout(game_id)

        assert result is not None
        assert result.started is True
        assert result.game_id == game_id
        assert result.chat_id == CHAT_ID
        assert result.first_round_id is not None
        assert result.first_telegram_id is not None
        assert result.deadline_at is not None

    async def test_player_ids_contains_all_players(self, store: Store):
        """player_ids содержит всех вступивших игроков."""
        game_id = await create_game(store)
        await join(store, game_id, USER_2_TID, "Bob")
        await join(store, game_id, USER_3_TID, "Carol")

        result = await store.game.handle_lobby_timeout(game_id)

        assert result is not None
        assert result.started is True
        assert set(result.player_ids) == {USER_1_TID, USER_2_TID, USER_3_TID}

    async def test_game_status_becomes_answering_after_autostart(
        self, store: Store
    ):
        """После автостарта get_active_game_id всё ещё возвращает game_id."""
        game_id = await create_game(store)
        await join(store, game_id, USER_2_TID, "Bob")

        await store.game.handle_lobby_timeout(game_id)

        assert await store.game.get_active_game_id(CHAT_ID) == game_id

    async def test_first_round_visible_in_recovery(self, store: Store):
        """После автостарта раунд появляется в recover_active_games."""
        game_id = await create_game(store)
        await join(store, game_id, USER_2_TID, "Bob")

        result = await store.game.handle_lobby_timeout(game_id)

        games = await store.game.recover_active_games()
        assert len(games) == 1
        assert games[0]["game_id"] == game_id
        assert games[0]["round_id"] == result.first_round_id

    async def test_deadline_at_is_in_future(self, store: Store):
        """deadline_at первого раунда в будущем."""
        from datetime import datetime, timezone
        game_id = await create_game(store)
        await join(store, game_id, USER_2_TID, "Bob")

        result = await store.game.handle_lobby_timeout(game_id)

        assert result.deadline_at > datetime.now(tz=timezone.utc)

    # отмена при нехватке игроков

    async def test_cancels_game_when_not_enough_players(self, store: Store):
        """
        Только создатель в лобби (1 игрок < минимум 2) -
        игра отменяется: started=False.
        """
        game_id = await create_game(store)

        result = await store.game.handle_lobby_timeout(game_id)

        assert result is not None
        assert result.started is False
        assert result.game_id == game_id
        assert result.chat_id == CHAT_ID

    async def test_cancelled_game_not_active(self, store: Store):
        """После отмены игра переходит в finished - get_active_game_id None."""
        game_id = await create_game(store)

        await store.game.handle_lobby_timeout(game_id)

        assert await store.game.get_active_game_id(CHAT_ID) is None

    async def test_cancelled_game_not_in_recovery(self, store: Store):
        """Отменённая игра не попадает в recover_active_games."""
        game_id = await create_game(store)

        await store.game.handle_lobby_timeout(game_id)

        assert await store.game.recover_active_games() == []

    async def test_new_game_can_start_after_cancellation(self, store: Store):
        """После отмены можно создать новую игру в том же чате."""
        game_id = await create_game(store)
        await store.game.handle_lobby_timeout(game_id)

        new_game_id, _ = await store.game.create_game(
            chat_id=CHAT_ID,
            chat_type=CHAT_TYPE,
            telegram_id=USER_1_TID,
            username="alice",
            firstname="Alice",
        )
        assert new_game_id != game_id

    async def test_returns_none_if_game_already_started(self, store: Store):
        """
        Игра уже запущена вручную - handle_lobby_timeout возвращает None
        (не трогает чужой статус).
        """
        game_id, _ = await setup_2p(store)

        result = await store.game.handle_lobby_timeout(game_id)

        assert result is None

    async def test_returns_none_if_game_already_finished(self, store: Store):
        """Завершённая игра - handle_lobby_timeout возвращает None."""
        game_id, start = await setup_2p(store)
        await store.game.handle_round_timeout(start.first_round_id)

        result = await store.game.handle_lobby_timeout(game_id)

        assert result is None

    async def test_returns_none_for_unknown_game(self, store: Store):
        """Несуществующий game_id - возвращает None, не бросает исключение."""
        result = await store.game.handle_lobby_timeout(game_id=9999)
        assert result is None

    async def test_second_call_returns_none(self, store: Store):
        """
        Повторный вызов после уже сработавшего таймаута возвращает None -
        планировщик может сработать дважды.
        """
        game_id = await create_game(store)
        await store.game.handle_lobby_timeout(game_id)

        result = await store.game.handle_lobby_timeout(game_id)
        assert result is None
