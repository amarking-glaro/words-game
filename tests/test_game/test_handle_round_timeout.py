from tests.test_game import *


class TestHandleRoundTimeout:

    # ветка waiting_word

    async def test_waiting_word_timeout_eliminates_and_continues(
        self, store: Store
    ):
        """
        3 игрока: первый не подаёт слово — выбывает по таймауту.
        Игра продолжается, открывается следующий раунд.
        accepted is None — признак ветки waiting_word (слово не было подано).
        """
        game_id, start = await setup_3p(store)

        result = await store.game.handle_round_timeout(start.first_round_id)

        assert result is not None
        assert result.game_id == game_id
        assert result.eliminated_telegram_id == start.first_telegram_id
        assert result.accepted is None
        assert result.game_finished is False
        assert result.next_round_id is not None
        assert result.next_round_id != start.first_round_id
        assert result.next_telegram_id is not None

    async def test_waiting_word_timeout_finishes_game(self, store: Store):
        """
        2 игрока: таймаут без слова выбивает первого.
        После выбывания остаётся 1 игрок — игра завершается.
        winner_telegram_id == второй игрок.
        """
        game_id, start = await setup_2p(store)

        result = await store.game.handle_round_timeout(start.first_round_id)

        assert result is not None
        assert result.accepted is None
        assert result.eliminated_telegram_id == start.first_telegram_id
        assert result.game_finished is True
        assert result.next_round_id is None
        assert result.winner_telegram_id == other(start.first_telegram_id)
        assert len(result.leaderboard) == 2

    async def test_returns_none_if_round_status_is_done(self, store: Store):
        """
        Защита от гонки планировщика: все проголосовали до таймера - раунд
        перешёл в done. Запоздавший таймаут должен вернуть None без изменений.
        """
        game_id, start = await setup_3p(store)
        first = start.first_telegram_id
        voter_a, voter_b = others_3p(first)

        sub = await store.game.submit_word(game_id, first, "apple", 500)
        await store.game.submit_vote(game_id, sub.word_id, voter_a, True)
        await store.game.submit_vote(game_id, sub.word_id, voter_b, True)

        result = await store.game.handle_round_timeout(start.first_round_id)
        assert result is None

    async def test_returns_none_if_round_already_timed_out(
        self, store: Store
    ):
        """
        Второй вызов таймаута для раунда, уже находящегося в статусе
        timeout, должен вернуть None — планировщик может сработать дважды
        (poll loop + основной таймер).
        """
        game_id, start = await setup_3p(store)
        await store.game.handle_round_timeout(start.first_round_id)

        result = await store.game.handle_round_timeout(start.first_round_id)
        assert result is None

    # ветка voting

    async def test_voting_timeout_nobody_voted_word_accepted(
        self, store: Store
    ):
        """
        3 игрока: первый подаёт слово, никто не голосует до таймаута.
        Правило: 0 голосов → слово принимается по умолчанию.
        Автор не выбывает, создаётся следующий раунд.
        """
        game_id, start = await setup_3p(store)
        first = start.first_telegram_id

        sub = await store.game.submit_word(game_id, first, "apple", 500)
        result = await store.game.handle_round_timeout(start.first_round_id)

        assert result is not None
        assert result.accepted is True
        assert result.word == "apple"
        assert result.word_id == sub.word_id
        assert result.yes_count == 0
        assert result.no_count == 0
        assert result.eliminated_telegram_id is None
        assert result.game_finished is False
        assert result.next_round_id is not None

    async def test_voting_timeout_partial_no_votes_word_rejected(
        self, store: Store
    ):
        """
        3 игрока: A подаёт слово, B голосует «против», C не успевает.
        all_votes непустой → применяется формула: 0 yes / 2 voters = 0 > 0.5 = False.
        Слово отклонено, A выбывает, игра продолжается с B и C.
        """
        game_id, start = await setup_3p(store)
        first = start.first_telegram_id
        voter_a, _ = others_3p(first)

        sub = await store.game.submit_word(game_id, first, "apple", 500)
        await store.game.submit_vote(game_id, sub.word_id, voter_a, False)
        result = await store.game.handle_round_timeout(start.first_round_id)

        assert result is not None
        assert result.accepted is False
        assert result.word == "apple"
        assert result.word_id == sub.word_id
        assert result.yes_count == 0
        assert result.no_count == 1
        assert result.eliminated_telegram_id == first
        assert result.game_finished is False
        assert result.next_round_id is not None

    async def test_voting_timeout_partial_yes_votes_word_accepted(
        self, store: Store
    ):
        """
        4 игрока: A подаёт слово, B и C голосуют «за» (2 из 3 возможных),
        D не успевает проголосовать — таймаут срабатывает.
        all_votes непустой → формула: 2/3 = 0.67 > 0.5 - принято, A не выбывает.
        """
        game_id, start = await setup_4p(store)
        first = start.first_telegram_id
        voter_a, voter_b, _ = others_4p(first)

        sub = await store.game.submit_word(game_id, first, "apple", 500)
        await store.game.submit_vote(game_id, sub.word_id, voter_a, True)
        await store.game.submit_vote(game_id, sub.word_id, voter_b, True)
        # voter_c (D) не голосует → таймаут разрешает с частичными результатами

        result = await store.game.handle_round_timeout(start.first_round_id)

        assert result is not None
        assert result.accepted is True
        assert result.word == "apple"
        assert result.word_id == sub.word_id
        assert result.yes_count == 2
        assert result.no_count == 0
        assert result.eliminated_telegram_id is None
        assert result.game_finished is False
        assert result.next_round_id is not None

    async def test_raises_if_round_not_found(self, store: Store):
        with pytest.raises(GameNotFoundError):
            await store.game.handle_round_timeout(round_id=9999)
