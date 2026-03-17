from tests.test_game import *


class TestCreateGame:
    async def test_returns_game_id_and_telegram_id(self, store: Store):
        game_id, tg_id = await store.game.create_game(
            chat_id=CHAT_ID,
            chat_type=CHAT_TYPE,
            telegram_id=USER_1_TID,
            username="alice",
            firstname="Alice",
        )
        assert isinstance(game_id, int)
        assert tg_id == USER_1_TID

    async def test_creates_chat_and_user_implicitly(self, store: Store):
        # create_game должен сам создать Chat и TgUser, если их нет
        game_id, _ = await store.game.create_game(
            chat_id=999,
            chat_type="supergroup",
            telegram_id=USER_1_TID,
            username=None,
            firstname="Alice",
        )
        assert isinstance(game_id, int)

    async def test_raises_if_active_game_exists(self, store: Store):
        await create_game(store)
        with pytest.raises(GameAlreadyExistsError):
            await create_game(store)  # вторая активная игра в том же чате

    async def test_finished_game_does_not_block_new_game(self, store: Store):
        """
        Завершённая игра не должна мешать созданию новой в том же чате.
        Сценарий: завершаем игру через таймаут первого раунда (2 игрока - 1 - конец),
        затем создаём новую игру.
        """
        game_id, start = await setup_2p(store)
        await store.game.handle_round_timeout(start.first_round_id)

        new_game_id, _ = await store.game.create_game(
            chat_id=CHAT_ID,
            chat_type=CHAT_TYPE,
            telegram_id=USER_1_TID,
            username="alice",
            firstname="Alice",
        )
        assert new_game_id != game_id
    
    async def test_different_chats_can_have_simultaneous_games(
        self, store: Store
    ):
        """Активные игры в разных чатах не мешают друг другу"""
        game_id_1, _ = await store.game.create_game(
            chat_id=100, chat_type=CHAT_TYPE,
            telegram_id=USER_1_TID, username=None, firstname="Alice",
        )
        game_id_2, _ = await store.game.create_game(
            chat_id=200, chat_type=CHAT_TYPE,
            telegram_id=USER_1_TID, username=None, firstname="Alice",
        )
        assert game_id_1 != game_id_2
