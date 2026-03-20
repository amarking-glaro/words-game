import React from 'react';
import { observer } from 'mobx-react-lite';
import { useParams } from 'react-router';
import { useRootStore } from 'store/hooks/useRootStore';
import { useLocalStore } from 'store/hooks/useLocalStore';
import { GameStore } from './GameStore';
import s from './GamePage.module.css';

const GamePage: React.FC = () => {
  const rootStore = useRootStore();
  const { id } = useParams<{ id: string }>();
  const store = useLocalStore(() => new GameStore(rootStore, Number(id)));

  if (!store.game) {
    return (
      <div className={s.root}>
        <div className={s.loading}>Загрузка игры...</div>
      </div>
    );
  }

  const round = store.currentRound;
  const timerPct = round
    ? Math.max(0, (store.secondsLeft / Math.ceil(
        (round.deadlineAt.getTime() - round.startedAt.getTime()) / 1000,
      )) * 100)
    : 0;

  return (
    <div className={s.root}>
      <div className={s.topBar}>
        <div className={s.players}>
          {store.activePlayers.map((p) => (
            <span
              key={p.playerId}
              className={`${s.playerChip} ${
                p.telegramId === store.currentPlayer?.telegramId
                  ? s.playerChip_active
                  : ''
              }`}
            >
              {p.firstname}
            </span>
          ))}
        </div>
        <button className={s.stopBtn} onClick={() => store.stopGame()}>
          ✕
        </button>
      </div>

      <div className={s.roundInfo}>
        {round ? (
          <>
            <div className={s.timerBar}>
              <div className={s.timerFill} style={{ width: `${timerPct}%` }} />
            </div>
            <div className={s.timerText}>
              {store.secondsLeft > 0 ? `${store.secondsLeft} сек` : 'Время вышло'}
            </div>

            <div className={s.lastWord}>
              {round.word ? (
                <>
                  <span className={s.lastWordLabel}>Последнее слово:</span>
                  <span className={s.lastWordValue}>«{round.word.word}»</span>
                  {store.requiredLetter && (
                    <span className={s.requiredLetter}>
                      Буква: <strong>{store.requiredLetter}</strong>
                    </span>
                  )}
                </>
              ) : (
                <span className={s.lastWordLabel}>Первый ход — любое слово</span>
              )}
            </div>

            <div className={s.turnInfo}>
              {store.isMyTurn ? (
                <span className={s.myTurn}>Ваш ход!</span>
              ) : (
                <span className={s.notMyTurn}>
                  Ход игрока: {store.currentPlayer?.firstname ?? '—'}
                </span>
              )}
            </div>
          </>
        ) : (
          <div className={s.waitingRound}>Ожидание раунда...</div>
        )}
      </div>

      {store.isMyTurn && (
        <div className={s.inputArea}>
          <input
            className={s.wordInput}
            type="text"
            placeholder={
              store.requiredLetter
                ? `Слово на «${store.requiredLetter}»...`
                : 'Введи слово...'
            }
            value={store.word}
            onChange={(e) => store.setWord(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && store.submitWord()}
            autoFocus
          />
          <button
            className={s.submitBtn}
            onClick={() => store.submitWord()}
            disabled={store.isSubmitting || !store.word.trim()}
          >
            {store.isSubmitting ? '...' : '→'}
          </button>
        </div>
      )}

      {store.submitError && <div className={s.error}>{store.submitError}</div>}

      {store.lastResult && <div className={s.result}>{store.lastResult}</div>}

      <div className={s.wordHistory}>
        <p className={s.historyLabel}>Использованные слова:</p>
        <div className={s.wordList}>
          {[...store.usedWords].reverse().map((w, i) => (
            <span key={i} className={s.wordBadge}>
              {w}
            </span>
          ))}
        </div>
      </div>
    </div>
  );
};

export { GamePage };
export default observer(GamePage);
