import React from 'react';
import { observer } from 'mobx-react-lite';
import { useParams } from 'react-router';
import { useRootStore } from 'store/hooks/useRootStore';
import { useLocalStore } from 'store/hooks/useLocalStore';
import { GameOverStore } from './GameOverStore';
import s from './GameOverPage.module.css';

const GameOverPage: React.FC = () => {
  const rootStore = useRootStore();
  const { id } = useParams<{ id: string }>();
  const store = useLocalStore(() => new GameOverStore(rootStore, Number(id)));

  if (!store.game) {
    return (
      <div className={s.root}>
        <div className={s.loading}>Загрузка...</div>
      </div>
    );
  }

  return (
    <div className={s.root}>
      <div className={s.hero}>
        <div className={s.resultIcon}>{store.isWinner ? '🏆' : '💀'}</div>
        <h1 className={s.resultTitle}>{store.isWinner ? 'Победа!' : 'Поражение'}</h1>
        {store.winner && (
          <p className={s.winnerName}>
            {store.isWinner ? 'Ты выиграл!' : `Победил ${store.winner.firstname}`}
          </p>
        )}
      </div>

      <div className={s.leaderboard}>
        <p className={s.tableTitle}>Итоги игры</p>
        {store.sortedPlayers.map((p, i) => (
          <div
            key={p.playerId}
            className={`${s.row} ${p.playerId === store.game?.winnerPlayerId ? s.row_winner : ''}`}
          >
            <span className={s.rank}>
              {i === 0 ? '🥇' : i === 1 ? '🥈' : i === 2 ? '🥉' : `${i + 1}.`}
            </span>
            <span className={s.playerName}>{p.firstname}</span>
            {!p.isActive && <span className={s.eliminated}>выбыл</span>}
          </div>
        ))}
      </div>

      <div className={s.actions}>
        <button className={s.playAgainBtn} onClick={() => store.playAgain()}>
          🔄 Играть снова
        </button>
      </div>
    </div>
  );
};

export { GameOverPage };
export default observer(GameOverPage);
