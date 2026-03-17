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

    async def test_returns_all_required_fields(self, store: Store):
        """Все поля, необходимые планировщику, присутствуют в результате"""
        game_id, start = await setup_2p(store)
        games = await store.game.recover_active_games()
        assert len(games) == 1
        g = games[0]
        assert "game_id" in g
        assert "chat_id" in g
        assert "round_id" in g
        assert "round_status" in g
        assert "current_player_id" in g
        assert "word_id" in g
        assert "deadline_at" in g
        assert g["chat_id"] == CHAT_ID
        assert g["current_player_id"] is not None

    async def test_returns_voting_round(self, store: Store):
        """
        Раунд в статусе voting (слово подано, голосование открыто)
        тоже попадает в recovery - планировщик должен обработать его таймаут.
        """
        game_id, start = await setup_2p(store)
        first = start.first_telegram_id

        sub = await store.game.submit_word(game_id, first, "apple", 500)

        games = await store.game.recover_active_games()
        assert len(games) == 1
        g = games[0]
        assert g["round_status"] == "voting"
        assert g["word_id"] == sub.word_id

    async def test_excludes_waiting_game_without_round(self, store: Store):
        """
        Игра в статусе waiting (ещё не запущена) не имеет активного раунда
        и не попадает в recovery.
        """
        await create_game(store)
        assert await store.game.recover_active_games() == []

    async def test_returns_multiple_active_games(self, store: Store):
        """
        Несколько игр в разных чатах - все попадают в recovery.
        """
        game_id_1, _ = await store.game.create_game(
            chat_id=100, chat_type=CHAT_TYPE,
            telegram_id=USER_1_TID, username=None, firstname="Alice",
        )
        await store.game.join_game(
            game_id=game_id_1, chat_id=100,
            telegram_id=USER_2_TID, username=None, firstname="Bob",
        )
        await store.game.start_game(game_id=game_id_1, telegram_id=USER_1_TID)

        game_id_2, _ = await store.game.create_game(
            chat_id=200, chat_type=CHAT_TYPE,
            telegram_id=USER_3_TID, username=None, firstname="Carol",
        )
        await store.game.join_game(
            game_id=game_id_2, chat_id=200,
            telegram_id=USER_4_TID, username=None, firstname="Dan",
        )
        await store.game.start_game(game_id=game_id_2, telegram_id=USER_3_TID)

        games = await store.game.recover_active_games()
        assert len(games) == 2
        game_ids = {g["game_id"] for g in games}
        assert game_id_1 in game_ids
        assert game_id_2 in game_ids

    async def test_finished_game_excluded_active_remains(self, store: Store):
        """
        Одна игра завершена, другая активна - в recovery только активная
        """
        # игра в CHAT_ID (100) - завершаем через таймаут
        game_id_1, start_1 = await setup_2p(store)
        await store.game.handle_round_timeout(start_1.first_round_id)

        # игра в другом чате - активная
        game_id_2, _ = await store.game.create_game(
            chat_id=200, chat_type=CHAT_TYPE,
            telegram_id=USER_3_TID, username=None, firstname="Carol",
        )
        await store.game.join_game(
            game_id=game_id_2, chat_id=200,
            telegram_id=USER_4_TID, username=None, firstname="Dan",
        )
        await store.game.start_game(game_id=game_id_2, telegram_id=USER_3_TID)

        games = await store.game.recover_active_games()
        assert len(games) == 1
        assert games[0]["game_id"] == game_id_2
