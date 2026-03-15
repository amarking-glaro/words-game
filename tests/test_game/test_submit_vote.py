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
        assert result.next_telegram_id == second  # ход переходит к другому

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
        Во 2 игровой партии это гарантированно происходит при первом отклонении.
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
        # нельзя голосовать, пока раунд в waiting_word (слово ещё не подано)
        game_id, start = await setup_2p(store)
        with pytest.raises(WrongRoundStatusError):
            await store.game.submit_vote(
                game_id=game_id,
                word_id=999,
                telegram_id=other(start.first_telegram_id),
                vote=True,
            )
