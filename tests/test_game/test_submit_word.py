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

    async def test_vote_deadline_is_in_future(self, store: Store):
        """vote_deadline_at должен быть в будущем относительно момента подачи."""
        from datetime import datetime, timezone
        game_id, start = await setup_2p(store)
        result = await store.game.submit_word(
            game_id, start.first_telegram_id, "apple", 500
        )
        assert result.vote_deadline_at > datetime.now(tz=timezone.utc)

    async def test_word_id_is_positive_int(self, store: Store):
        """word_id - корректный целочисленный идентификатор."""
        game_id, start = await setup_2p(store)
        result = await store.game.submit_word(
            game_id, start.first_telegram_id, "apple", 500
        )
        assert isinstance(result.word_id, int)
        assert result.word_id > 0

    async def test_raises_wrong_round_status_after_word_submitted(
        self, store: Store
    ):
        """После подачи слова раунд в voting - второе слово недопустимо."""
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

    async def test_first_round_accepts_any_word(self, store: Store):
        """
        В первом раунде нет предыдущего принятого слова -
        любое слово проходит проверку первой буквы.
        """
        game_id, start = await setup_2p(store)
        result = await store.game.submit_word(
            game_id, start.first_telegram_id, "zebra", 500
        )
        assert result.word == "zebra"

    async def test_valid_second_word_accepted(self, store: Store):
        """
        Правило «первая буква = последняя буква предыдущего принятого слова»
        начинает работать начиная со второго раунда.
        Цепочка: round 1 - «apple» ('e'), round 2 - «elephant» ('e' == 'e').
        """
        game_id, start = await setup_2p(store)
        first = start.first_telegram_id
        second = other(first)

        sub = await store.game.submit_word(game_id, first, "apple", 500)
        vote = await store.game.submit_vote(game_id, sub.word_id, second, True)
        assert vote.accepted

        # раунд 2: second подаёт слово, first голосует (не second - он автор)
        sub2 = await store.game.submit_word(game_id, second, "elephant", 500)
        vote2 = await store.game.submit_vote(game_id, sub2.word_id, first, True)
        assert vote2.accepted

    async def test_raises_invalid_word_wrong_first_letter(self, store: Store):
        """
        Раунд 2: второй игрок обязан начать на «e» (последняя буква «apple»).
        Слово «orange» начинается на «o» - InvalidWordError.
        """
        game_id, start = await setup_2p(store)
        first = start.first_telegram_id
        second = other(first)

        sub = await store.game.submit_word(game_id, first, "apple", 500)
        vote = await store.game.submit_vote(game_id, sub.word_id, second, True)
        assert vote.accepted

        with pytest.raises(InvalidWordError):
            await store.game.submit_word(game_id, second, "orange", 500)

    async def test_raises_invalid_word_repeated(self, store: Store):
        """
        Повторное использование уже принятого слова недопустимо.
        Цепочка: «apple» → «era» → «apple» снова (начинается на 'a' после 'a').
        """
        game_id, start = await setup_3p(store)
        first = start.first_telegram_id
        voter_a, voter_b = others_3p(first)

        # раунд 1: «apple» принято
        sub1 = await store.game.submit_word(game_id, first, "apple", 500)
        await store.game.submit_vote(game_id, sub1.word_id, voter_a, True)
        r1 = await store.game.submit_vote(game_id, sub1.word_id, voter_b, True)
        assert r1.accepted

        # раунд 2: следующий игрок подаёт «era» (на 'e'), принято
        next1 = r1.next_telegram_id
        voters_r2 = [
            t for t in [USER_1_TID, USER_2_TID, USER_3_TID] if t != next1
        ]
        sub2 = await store.game.submit_word(game_id, next1, "era", 500)
        await store.game.submit_vote(game_id, sub2.word_id, voters_r2[0], True)
        r2 = await store.game.submit_vote(
            game_id, sub2.word_id, voters_r2[1], True
        )
        assert r2.accepted

        # раунд 3: пытаемся снова подать «apple» (на 'a' после «era»)
        next2 = r2.next_telegram_id
        with pytest.raises(InvalidWordError):
            await store.game.submit_word(game_id, next2, "apple", 500)

    async def test_word_ending_with_soft_sign_uses_previous_letter(
        self, store: Store
    ):
        """
        Слова на «ь», «ъ», «ы» - используется предыдущая значимая буква.
        «конь» → следующее слово должно начинаться на «н», не «ь».
        """
        game_id, start = await setup_2p(store)
        first = start.first_telegram_id
        second = other(first)

        sub = await store.game.submit_word(game_id, first, "конь", 500)
        vote = await store.game.submit_vote(game_id, sub.word_id, second, True)
        assert vote.accepted

        # раунд 2: second подаёт слово на «н» - должно пройти проверку
        sub2 = await store.game.submit_word(game_id, second, "норка", 500)
        assert sub2.word == "норка"

    async def test_word_ending_with_soft_sign_rejects_wrong_letter(
        self, store: Store
    ):
        """
        После «конь» нельзя начинать не на «н» - InvalidWordError.
        """
        game_id, start = await setup_2p(store)
        first = start.first_telegram_id
        second = other(first)

        sub = await store.game.submit_word(game_id, first, "конь", 500)
        vote = await store.game.submit_vote(game_id, sub.word_id, second, True)
        assert vote.accepted

        with pytest.raises(InvalidWordError):
            await store.game.submit_word(game_id, second, "облако", 500)

    async def test_raises_player_not_found_for_unknown_user(
        self, store: Store
    ):
        """Пользователь не участвующий в игре не может подать слово."""
        game_id, start = await setup_2p(store)
        with pytest.raises(Exception):
            await store.game.submit_word(game_id, USER_4_TID, "apple", 500)

    async def test_two_words_same_length_chain(self, store: Store):
        """
        Трёхраундовая цепочка проходит полностью без ошибок:
        «apple» → «elephant» → «tornado» → все слова приняты.
        Проверяет что last_word обновляется корректно между раундами.
        """
        game_id, start = await setup_3p(store)
        first = start.first_telegram_id
        voter_a, voter_b = others_3p(first)

        # раунд 1: «apple» ('e')
        sub1 = await store.game.submit_word(game_id, first, "apple", 500)
        await store.game.submit_vote(game_id, sub1.word_id, voter_a, True)
        r1 = await store.game.submit_vote(game_id, sub1.word_id, voter_b, True)
        assert r1.accepted
        assert r1.last_word == "apple"

        # раунд 2: «elephant» ('t'), начинается на 'e'
        next1 = r1.next_telegram_id
        voters_r2 = [
            t for t in [USER_1_TID, USER_2_TID, USER_3_TID] if t != next1
        ]
        sub2 = await store.game.submit_word(game_id, next1, "elephant", 500)
        await store.game.submit_vote(game_id, sub2.word_id, voters_r2[0], True)
        r2 = await store.game.submit_vote(
            game_id, sub2.word_id, voters_r2[1], True
        )
        assert r2.accepted
        assert r2.last_word == "elephant"

        # раунд 3: «tornado» начинается на 't'
        next2 = r2.next_telegram_id
        voters_r3 = [
            t for t in [USER_1_TID, USER_2_TID, USER_3_TID] if t != next2
        ]
        sub3 = await store.game.submit_word(game_id, next2, "tornado", 500)
        await store.game.submit_vote(game_id, sub3.word_id, voters_r3[0], True)
        r3 = await store.game.submit_vote(
            game_id, sub3.word_id, voters_r3[1], True
        )
        assert r3.accepted
        assert r3.last_word == "tornado"
