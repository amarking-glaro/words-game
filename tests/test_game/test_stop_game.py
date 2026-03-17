from tests.test_game import *


class TestStopGame:

    # успешные сценарии

    async def test_returns_game_id_and_round_id_when_round_active(
        self, store: Store
    ):
        """
        Активная игра с открытым раундом: stop_game возвращает
        (game_id, round_id) активного раунда.
        """
        game_id, start = await setup_2p(store)
        returned_game_id, round_id = await store.game.stop_game(
            chat_id=CHAT_ID, telegram_id=USER_1_TID
        )
        assert returned_game_id == game_id
        assert round_id == start.first_round_id

    async def test_returns_none_round_id_when_no_active_round(
        self, store: Store
    ):
        """
        Игра в статусе waiting (раунд ещё не создан) - round_id == None.
        """
        game_id = await create_game(store)
        returned_game_id, round_id = await store.game.stop_game(
            chat_id=CHAT_ID, telegram_id=USER_1_TID
        )
        assert returned_game_id == game_id
        assert round_id is None

    async def test_game_status_becomes_finished(self, store: Store):
        """
        После stop_game игра переходит в finished -
        get_active_game_id возвращает None.
        """
        await setup_2p(store)
        await store.game.stop_game(
            chat_id=CHAT_ID, telegram_id=USER_1_TID
        )
        assert await store.game.get_active_game_id(CHAT_ID) is None

    async def test_active_round_status_becomes_timeout(self, store: Store):
        """
        Активный раунд при остановке игры переводится в статус timeout -
        recover_active_games возвращает пустой список.
        """
        await setup_2p(store)
        await store.game.stop_game(
            chat_id=CHAT_ID, telegram_id=USER_1_TID
        )
        assert await store.game.recover_active_games() == []

    async def test_stop_game_in_voting_round(self, store: Store):
        """
        Игра с раундом в статусе voting (слово подано) тоже останавливается.
        round_id возвращается корректно.
        """
        game_id, start = await setup_2p(store)
        first = start.first_telegram_id

        await store.game.submit_word(game_id, first, "apple", 500)

        returned_game_id, round_id = await store.game.stop_game(
            chat_id=CHAT_ID, telegram_id=first
        )
        assert returned_game_id == game_id
        assert round_id == start.first_round_id
        assert await store.game.get_active_game_id(CHAT_ID) is None

    async def test_any_active_player_can_stop_game(self, store: Store):
        """
        Остановить игру может любой активный участник, не только создатель.
        """
        game_id, start = await setup_2p(store)
        second = other(start.first_telegram_id)

        returned_game_id, _ = await store.game.stop_game(
            chat_id=CHAT_ID, telegram_id=second
        )
        assert returned_game_id == game_id
        assert await store.game.get_active_game_id(CHAT_ID) is None

    async def test_new_game_can_be_created_after_stop(self, store: Store):
        """
        После остановки игры можно создать новую в том же чате.
        """
        game_id, _ = await setup_2p(store)
        await store.game.stop_game(chat_id=CHAT_ID, telegram_id=USER_1_TID)

        new_game_id, _ = await store.game.create_game(
            chat_id=CHAT_ID,
            chat_type=CHAT_TYPE,
            telegram_id=USER_1_TID,
            username="alice",
            firstname="Alice",
        )
        assert new_game_id != game_id

    # исключения

    async def test_raises_game_not_found_when_no_active_game(
        self, store: Store
    ):
        """Нет активной игры в чате - GameNotFoundError."""
        with pytest.raises(GameNotFoundError):
            await store.game.stop_game(
                chat_id=CHAT_ID, telegram_id=USER_1_TID
            )

    async def test_raises_game_not_found_after_finished(self, store: Store):
        """
        Завершённая игра не считается активной -
        повторный stop_game бросает GameNotFoundError.
        """
        _, start = await setup_2p(store)
        await store.game.stop_game(chat_id=CHAT_ID, telegram_id=USER_1_TID)

        with pytest.raises(GameNotFoundError):
            await store.game.stop_game(
                chat_id=CHAT_ID, telegram_id=USER_1_TID
            )

    async def test_raises_player_not_found_for_unknown_user(
        self, store: Store
    ):
        """Пользователь не в чате - PlayerNotFoundError."""
        await setup_2p(store)
        with pytest.raises(PlayerNotFoundError):
            await store.game.stop_game(
                chat_id=CHAT_ID, telegram_id=USER_4_TID
            )

    async def test_raises_player_not_found_for_eliminated_player(
        self, store: Store
    ):
        """
        Выбывший игрок (is_active=False) не может остановить игру.
        Цепочка: 3 игрока, first выбывает по таймауту,
        затем пытается вызвать stop_game.
        """
        game_id, start = await setup_3p(store)
        first = start.first_telegram_id

        await store.game.handle_round_timeout(start.first_round_id)

        with pytest.raises(PlayerNotFoundError):
            await store.game.stop_game(
                chat_id=CHAT_ID, telegram_id=first
            )
