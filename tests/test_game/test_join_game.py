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
        """После start_game игра в answering - присоединиться нельзя."""
        game_id, _ = await setup_2p(store)
        with pytest.raises(GameNotWaitingError):
            await join(store, game_id, USER_3_TID, "Carol")

    async def test_raises_player_already_in_game(self, store: Store):
        """USER_1_TID уже добавлен как создатель при create_game."""
        game_id = await create_game(store)
        with pytest.raises(PlayerAlreadyInGameError):
            await join(store, game_id, USER_1_TID, "Alice")

    async def test_multiple_players_join_successfully(self, store: Store):
        """Три игрока последовательно присоединяются без ошибок."""
        game_id = await create_game(store)
        await join(store, game_id, USER_2_TID, "Bob")
        await join(store, game_id, USER_3_TID, "Carol")
        # если не было исключений - тест прошёл
        # проверяем, что игру теперь можно запустить (минимум 2 игрока есть)
        result = await start(store, game_id)
        assert len(result.player_ids) == 3

    async def test_same_player_different_games(self, store: Store):
        """
        Один telegram_id может участвовать в разных играх
        (в разных чатах - разные TgUser записи).
        """
        game_id_1, _ = await store.game.create_game(
            chat_id=100, chat_type=CHAT_TYPE,
            telegram_id=USER_1_TID, username=None, firstname="Alice",
        )
        game_id_2, _ = await store.game.create_game(
            chat_id=200, chat_type=CHAT_TYPE,
            telegram_id=USER_2_TID, username=None, firstname="Bob",
        )
        # USER_2_TID присоединяется к первой игре (другой чат)
        tg_id = await store.game.join_game(
            game_id=game_id_1,
            chat_id=100,
            telegram_id=USER_2_TID,
            username="bob",
            firstname="Bob",
        )
        assert tg_id == USER_2_TID

    async def test_raises_game_not_waiting_after_finished(
        self, store: Store
    ):
        """Завершённая игра тоже не принимает новых игроков."""
        game_id, start_result = await setup_2p(store)
        await store.game.handle_round_timeout(start_result.first_round_id)
        with pytest.raises(GameNotWaitingError):
            await join(store, game_id, USER_3_TID, "Carol")
