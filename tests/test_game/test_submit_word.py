from tests.test_game import *


class TestSubmitWord:
    async def test_accepts_word_and_transitions_round_to_voting(
        self, store: Store
    ):
        game_id, start = await setup_2p(store)
        result = await store.game.submit_word(
            game_id=game_id,
            telegram_id=start.first_telegram_id,
            word="apple",
            response_time_ms=1000,
        )
        assert isinstance(result, WordSubmitResult)
        assert result.word == "apple"
        assert result.round_id == start.first_round_id
        assert result.vote_deadline_at is not None

    async def test_raises_wrong_round_status_after_word_submitted(
        self, store: Store
    ):
        # после подачи слова в round.voting — второе слово недопустимо
        game_id, start = await setup_2p(store)
        await store.game.submit_word(
            game_id, start.first_telegram_id, "apple", 500
        )
        with pytest.raises(WrongRoundStatusError):
            await store.game.submit_word(
                game_id, start.first_telegram_id, "elephant", 500
            )

    async def test_raises_not_your_turn(self, store: Store):
        game_id, start = await setup_2p(store)
        with pytest.raises(NotYourTurnError):
            await store.game.submit_word(
                game_id, other(start.first_telegram_id), "apple", 500
            )

    async def test_raises_valid_second_word(self, store: Store):
        """
        Правило «первая буква = последняя буква предыдущего принятого слова»
        начинает работать, начиная со второго раунда.

        Цепочка: round 1 — первый игрок подаёт «apple»,
        round 2 — второй игрок обязан начать на «e».
        """
        game_id, start = await setup_2p(store)
        first = start.first_telegram_id
        second = other(first)

        # завершаем раунд 1 с принятым словом "apple" (last char = 'e')
        sub = await store.game.submit_word(game_id, first, "apple", 500)
        vote = await store.game.submit_vote(game_id, sub.word_id, second, True)
        assert vote.accepted

        # раунд 2: второй игрок подаёт "elephant" ('e' == 'e')
        sub = await store.game.submit_word(game_id, second, "elephant", 500)
        vote = await store.game.submit_vote(game_id, sub.word_id, second, True)
        assert vote.accepted

    async def test_raises_invalid_word_wrong_first_letter(self, store: Store):
        """
        Правило «первая буква = последняя буква предыдущего принятого слова»
        начинает работать начиная со второго раунда.

        Цепочка: round 1 — первый игрок подаёт «apple» (принято),
        round 2 — второй игрок обязан начать на «e», а не на «o».
        """
        game_id, start = await setup_2p(store)
        first = start.first_telegram_id
        second = other(first)

        # Завершаем раунд 1 с принятым словом "apple" (last char = 'e')
        sub = await store.game.submit_word(game_id, first, "apple", 500)
        vote = await store.game.submit_vote(game_id, sub.word_id, second, True)
        assert vote.accepted

        # раунд 2: второй игрок подаёт "orange" ('o' != 'e') - ошибка
        with pytest.raises(InvalidWordError):
            await store.game.submit_word(game_id, second, "orange", 500)
