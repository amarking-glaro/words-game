from tests.test_game import *


class TestHandleRoundTimeout:

    # ветка waiting_word

    async def test_waiting_word_timeout_eliminates_and_continues(
        self, store: Store
    ):
        """
        3 игрока: первый не подаёт слово - выбывает по таймауту.
        Игра продолжается, открывается следующий раунд.
        accepted is None - признак ветки waiting_word (слово не было подано).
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

    async def test_waiting_word_timeout_next_player_is_not_eliminated(
        self, store: Store
    ):
        """После таймаута next_telegram_id не равен выбывшему игроку."""
        game_id, start = await setup_3p(store)

        result = await store.game.handle_round_timeout(start.first_round_id)

        assert result is not None
        assert result.next_telegram_id != result.eliminated_telegram_id

    async def test_waiting_word_timeout_last_word_is_none_on_first_round(
        self, store: Store
    ):
        """В первом раунде принятых слов ещё нет - last_word должен быть None."""
        game_id, start = await setup_3p(store)

        result = await store.game.handle_round_timeout(start.first_round_id)

        assert result is not None
        assert result.last_word is None

    async def test_waiting_word_timeout_last_word_preserved(
        self, store: Store
    ):
        """
        Если до таймаута было принятое слово - last_word содержит его.
        Цепочка: раунд 1 принят («apple»), раунд 2 - таймаут.
        last_word в результате таймаута == «apple».
        """
        game_id, start = await setup_3p(store)
        first = start.first_telegram_id
        voter_a, voter_b = others_3p(first)

        # раунд 1: принять слово
        sub = await store.game.submit_word(game_id, first, "apple", 500)
        await store.game.submit_vote(game_id, sub.word_id, voter_a, True)
        vote = await store.game.submit_vote(game_id, sub.word_id, voter_b, True)
        assert vote.accepted

        # раунд 2: таймаут
        result = await store.game.handle_round_timeout(vote.next_round_id)

        assert result is not None
        assert result.accepted is None
        assert result.last_word == "apple"

    async def test_waiting_word_timeout_finishes_game(self, store: Store):
        """
        2 игрока: таймаут без слова выбивает первого.
        После выбывания остаётся 1 игрок - игра завершается.
        winner_telegram_id == второй игрок.
        """
        game_id, start = await setup_2p(store)

        result = await store.game.handle_round_timeout(start.first_round_id)

        assert result is not None
        assert result.accepted is None
        assert result.eliminated_telegram_id == start.first_telegram_id
        assert result.game_finished is True
        assert result.next_round_id is None
        assert result.next_telegram_id is None
        assert result.winner_telegram_id == other(start.first_telegram_id)
        assert len(result.leaderboard) == 2

    async def test_waiting_word_timeout_leaderboard_order(self, store: Store):
        """
        При завершении игры через таймаут leaderboard содержит обоих игроков.
        Победитель (без выбывания) стоит первым.
        """
        game_id, start = await setup_2p(store)
        winner_tid = other(start.first_telegram_id)

        result = await store.game.handle_round_timeout(start.first_round_id)

        assert result is not None
        assert result.game_finished is True
        assert result.leaderboard[0]["telegram_id"] == winner_tid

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
        timeout, должен вернуть None - планировщик может сработать дважды
        (poll loop + основной таймер).
        """
        game_id, start = await setup_3p(store)
        await store.game.handle_round_timeout(start.first_round_id)

        result = await store.game.handle_round_timeout(start.first_round_id)
        assert result is None

    async def test_raises_if_round_not_found(self, store: Store):
        with pytest.raises(GameNotFoundError):
            await store.game.handle_round_timeout(round_id=9999)

    # ветка voting

    async def test_voting_timeout_nobody_voted_word_accepted(
        self, store: Store
    ):
        """
        3 игрока: первый подаёт слово, никто не голосует до таймаута.
        Правило: 0 голосов - слово принимается по умолчанию.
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
        assert result.last_word == "apple"

    async def test_voting_timeout_nobody_voted_next_player_not_author(
        self, store: Store
    ):
        """
        При принятии слова по умолчанию (0 голосов) следующий ход
        переходит к игроку после автора, а не к самому автору.
        """
        game_id, start = await setup_3p(store)
        first = start.first_telegram_id

        await store.game.submit_word(game_id, first, "apple", 500)
        result = await store.game.handle_round_timeout(start.first_round_id)

        assert result is not None
        assert result.next_telegram_id != first

    async def test_voting_timeout_partial_no_votes_word_rejected(
        self, store: Store
    ):
        """
        3 игрока: A подаёт слово, B голосует «против», C не успевает.
        all_votes непустой - формула: 0 yes / 2 voters = 0 > 0.5 = False.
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

    async def test_voting_timeout_partial_no_votes_last_word_is_none(
        self, store: Store
    ):
        """
        Слово отклонено при таймауте - last_word должен быть None,
        так как принятых слов в игре ещё не было.
        """
        game_id, start = await setup_3p(store)
        first = start.first_telegram_id
        voter_a, _ = others_3p(first)

        sub = await store.game.submit_word(game_id, first, "apple", 500)
        await store.game.submit_vote(game_id, sub.word_id, voter_a, False)
        result = await store.game.handle_round_timeout(start.first_round_id)

        assert result is not None
        assert result.accepted is False
        assert result.last_word is None

    async def test_voting_timeout_partial_yes_votes_word_accepted(
        self, store: Store
    ):
        """
        4 игрока: A подаёт слово, B и C голосуют «за» (2 из 3 возможных),
        D не успевает проголосовать - таймаут срабатывает.
        all_votes непустой - формула: 2/3 = 0.67 > 0.5 - принято, A не выбывает.
        """
        game_id, start = await setup_4p(store)
        first = start.first_telegram_id
        voter_a, voter_b, _ = others_4p(first)

        sub = await store.game.submit_word(game_id, first, "apple", 500)
        await store.game.submit_vote(game_id, sub.word_id, voter_a, True)
        await store.game.submit_vote(game_id, sub.word_id, voter_b, True)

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

    async def test_voting_timeout_finishes_game_on_rejection(
        self, store: Store
    ):
        """
        3 игрока: A подаёт слово, B голосует «против», C не успевает.
        all_votes непустой - применяется формула: 0 yes / 2 voters = 0 > 0.5 = False.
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

    async def test_voting_timeout_round_number_is_one_for_first_round(
        self, store: Store
    ):
        """round_number == 1 для первого раунда игры."""
        game_id, start = await setup_3p(store)
        first = start.first_telegram_id

        await store.game.submit_word(game_id, first, "apple", 500)
        result = await store.game.handle_round_timeout(start.first_round_id)

        assert result is not None
        assert result.round_number == 1

    async def test_voting_timeout_round_number_increments(self, store: Store):
        """
        round_number корректно инкрементируется:
        раунд 1 принят, раунд 2 завершается таймаутом - round_number == 2.
        """
        game_id, start = await setup_3p(store)
        first = start.first_telegram_id
        voter_a, voter_b = others_3p(first)

        # раунд 1: принять слово
        sub = await store.game.submit_word(game_id, first, "apple", 500)
        await store.game.submit_vote(game_id, sub.word_id, voter_a, True)
        vote = await store.game.submit_vote(game_id, sub.word_id, voter_b, True)
        assert vote.accepted

        # раунд 2: слово подано, таймаут голосования
        sub2 = await store.game.submit_word(
            game_id, vote.next_telegram_id, "elephant", 500
        )
        result = await store.game.handle_round_timeout(vote.next_round_id)

        assert result is not None
        assert result.round_number == 2
