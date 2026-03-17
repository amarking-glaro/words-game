from tests.test_game import *


class TestSubmitVote:
    async def test_voting_stays_open_until_all_voted(self, store: Store):
        """
        Автор слова не участвует в голосовании за своё слово.
        В 3 игровой партии есть 2 голосующих: после первого голоса
        voting_closed должен оставаться False.
        """
        game_id, start = await setup_3p(store)
        first = start.first_telegram_id
        voter_a, _ = others_3p(first)

        sub = await store.game.submit_word(game_id, first, "apple", 500)
        result = await store.game.submit_vote(
            game_id, sub.word_id, voter_a, True
        )

        assert result.voting_closed is False
        assert result.accepted is None
        assert result.yes_count == 1

    async def test_voting_closes_word_accepted(self, store: Store):
        game_id, start = await setup_2p(store)
        first = start.first_telegram_id
        second = other(first)

        sub = await store.game.submit_word(game_id, first, "apple", 500)
        result = await store.game.submit_vote(
            game_id, sub.word_id, second, True
        )

        assert result.voting_closed is True
        assert result.accepted is True
        assert result.next_round_id is not None
        assert result.next_telegram_id == second

    async def test_voting_closes_word_rejected_eliminates_author(
        self, store: Store
    ):
        """
        При отклонении слова автор немедленно выбывает (is_active = False).
        Во 2 игровой партии это одновременно завершает игру.
        """
        game_id, start = await setup_2p(store)
        first = start.first_telegram_id
        second = other(first)

        sub = await store.game.submit_word(game_id, first, "apple", 500)
        result = await store.game.submit_vote(
            game_id, sub.word_id, second, False
        )

        assert result.voting_closed is True
        assert result.accepted is False
        assert result.eliminated_telegram_id == first
        assert result.reason == "vote_rejected"

    async def test_game_finishes_when_one_player_left(self, store: Store):
        """
        Как только активных игроков остаётся 1, game_finished = True
        и возвращается победитель с лидербордом.
        """
        game_id, start = await setup_2p(store)
        first = start.first_telegram_id
        second = other(first)

        sub = await store.game.submit_word(game_id, first, "apple", 500)
        result = await store.game.submit_vote(
            game_id, sub.word_id, second, False
        )

        assert result.game_finished is True
        assert result.winner_telegram_id == second
        assert len(result.leaderboard) == 2

    async def test_raises_already_voted(self, store: Store):
        game_id, start = await setup_3p(store)
        first = start.first_telegram_id
        voter, _ = others_3p(first)

        sub = await store.game.submit_word(game_id, first, "apple", 500)
        await store.game.submit_vote(game_id, sub.word_id, voter, True)

        with pytest.raises(AlreadyVotedError):
            await store.game.submit_vote(game_id, sub.word_id, voter, False)

    async def test_raises_wrong_round_status_without_active_voting(
        self, store: Store
    ):
        """Нельзя голосовать пока раунд в waiting_word."""
        game_id, start = await setup_2p(store)
        with pytest.raises(WrongRoundStatusError):
            await store.game.submit_vote(
                game_id=game_id,
                word_id=999,
                telegram_id=other(start.first_telegram_id),
                vote=True,
            )

    async def test_raises_if_author_tries_to_vote(self, store: Store):
        """Автор слова не может голосовать за своё слово."""
        game_id, start = await setup_2p(store)
        first = start.first_telegram_id

        sub = await store.game.submit_word(game_id, first, "apple", 500)
        with pytest.raises(AlreadyVotedError):
            await store.game.submit_vote(
                game_id, sub.word_id, first, True
            )

    async def test_vote_counts_tracked_correctly(self, store: Store):
        """
        4 игрока: двое голосуют за, один против - счётчики корректны
        после каждого голоса.
        """
        game_id, start = await setup_4p(store)
        first = start.first_telegram_id
        voter_a, voter_b, voter_c = others_4p(first)

        sub = await store.game.submit_word(game_id, first, "apple", 500)

        r1 = await store.game.submit_vote(game_id, sub.word_id, voter_a, True)
        assert r1.yes_count == 1
        assert r1.no_count == 0
        assert r1.voting_closed is False

        r2 = await store.game.submit_vote(game_id, sub.word_id, voter_b, False)
        assert r2.yes_count == 1
        assert r2.no_count == 1
        assert r2.voting_closed is False

        r3 = await store.game.submit_vote(game_id, sub.word_id, voter_c, True)
        assert r3.yes_count == 2
        assert r3.no_count == 1
        assert r3.voting_closed is True
        assert r3.accepted is True   # 2/3 = 0.67 > 0.5

    async def test_accepted_word_sets_last_word(self, store: Store):
        """После принятия слова last_word содержит это слово."""
        game_id, start = await setup_2p(store)
        first = start.first_telegram_id
        second = other(first)

        sub = await store.game.submit_word(game_id, first, "apple", 500)
        result = await store.game.submit_vote(
            game_id, sub.word_id, second, True
        )

        assert result.accepted is True
        assert result.last_word == "apple"

    async def test_rejected_word_last_word_is_none_on_first_round(
        self, store: Store
    ):
        """
        Слово отклонено в первом раунде - принятых слов ещё не было,
        last_word должен быть None.
        """
        game_id, start = await setup_2p(store)
        first = start.first_telegram_id
        second = other(first)

        sub = await store.game.submit_word(game_id, first, "apple", 500)
        result = await store.game.submit_vote(
            game_id, sub.word_id, second, False
        )

        assert result.accepted is False
        assert result.last_word is None

    async def test_next_round_id_differs_from_current(self, store: Store):
        """После закрытия голосования next_round_id - новый раунд."""
        game_id, start = await setup_3p(store)
        first = start.first_telegram_id
        voter_a, voter_b = others_3p(first)

        sub = await store.game.submit_word(game_id, first, "apple", 500)
        await store.game.submit_vote(game_id, sub.word_id, voter_a, True)
        result = await store.game.submit_vote(
            game_id, sub.word_id, voter_b, True
        )

        assert result.voting_closed is True
        assert result.next_round_id is not None
        assert result.next_round_id != start.first_round_id

    async def test_round_number_increments_across_rounds(self, store: Store):
        """
        round_number корректно отражает номер завершённого раунда:
        раунд 1 - round_number == 1, раунд 2 - round_number == 2.
        """
        game_id, start = await setup_3p(store)
        first = start.first_telegram_id
        voter_a, voter_b = others_3p(first)

        # раунд 1
        sub = await store.game.submit_word(game_id, first, "apple", 500)
        await store.game.submit_vote(game_id, sub.word_id, voter_a, True)
        r1 = await store.game.submit_vote(game_id, sub.word_id, voter_b, True)
        assert r1.round_number == 1

        # раунд 2
        sub2 = await store.game.submit_word(
            game_id, r1.next_telegram_id, "elephant", 500
        )
        # голосующие - все кроме автора раунда 2
        voters_r2 = [
            t for t in [USER_1_TID, USER_2_TID, USER_3_TID]
            if t != r1.next_telegram_id
        ]
        await store.game.submit_vote(
            game_id, sub2.word_id, voters_r2[0], True
        )
        r2 = await store.game.submit_vote(
            game_id, sub2.word_id, voters_r2[1], True
        )
        assert r2.round_number == 2

    async def test_leaderboard_present_on_game_finish(self, store: Store):
        """
        При завершении игры leaderboard содержит всех игроков
        с корректными полями.
        """
        game_id, start = await setup_2p(store)
        first = start.first_telegram_id
        second = other(first)

        sub = await store.game.submit_word(game_id, first, "apple", 500)
        result = await store.game.submit_vote(
            game_id, sub.word_id, second, False
        )

        assert result.game_finished is True
        assert len(result.leaderboard) == 2
        tids = {row["telegram_id"] for row in result.leaderboard}
        assert tids == {first, second}
        for row in result.leaderboard:
            assert "firstname" in row
            assert "word_count" in row
            assert "best_time_ms" in row
