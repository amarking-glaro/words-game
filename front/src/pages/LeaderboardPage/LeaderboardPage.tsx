import React from 'react';
import { observer } from 'mobx-react-lite';
import { useRootStore } from 'store/hooks/useRootStore';
import { useLocalStore } from 'store/hooks/useLocalStore';
import { useRouterStore } from 'store/hooks/globalStores';
import { LeaderboardStore } from './LeaderboardStore';
import s from './LeaderboardPage.module.css';

const MEDALS = ['🥇', '🥈', '🥉'];

const LeaderboardPage: React.FC = () => {
  const rootStore = useRootStore();
  const router = useRouterStore();
  const store = useLocalStore(() => new LeaderboardStore(rootStore));

  return (
    <div className={s.root}>
      <div className={s.header}>
        <button className={s.back} onClick={() => router.goBack()}>
          ← Назад
        </button>
        <h2 className={s.title}>Таблица лидеров</h2>
      </div>

      {store.isLoading && <div className={s.loading}>Загрузка...</div>}
      {store.error && <div className={s.error}>{store.error}</div>}

      {!store.isLoading && store.entries.length === 0 && !store.error && (
        <div className={s.empty}>Пока никто не сыграл. Будь первым! 🎮</div>
      )}

      <div className={s.list}>
        {store.entries.map((entry, i) => (
          <div key={entry.telegramId} className={s.row}>
            <span className={s.rank}>
              {i < 3 ? MEDALS[i] : <span className={s.rankNum}>{i + 1}</span>}
            </span>
            <div className={s.info}>
              <span className={s.name}>{entry.firstname}</span>
              {entry.username && (
                <span className={s.username}>@{entry.username}</span>
              )}
            </div>
            <div className={s.stats}>
              <span className={s.stat}>
                <span className={s.statValue}>{entry.wins}</span>
                <span className={s.statLabel}>побед</span>
              </span>
              <span className={s.stat}>
                <span className={s.statValue}>
                  {(entry.winRate * 100).toFixed(0)}%
                </span>
                <span className={s.statLabel}>винрейт</span>
              </span>
              <span className={s.stat}>
                <span className={s.statValue}>{entry.totalWords}</span>
                <span className={s.statLabel}>слов</span>
              </span>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
};

export { LeaderboardPage };
export default observer(LeaderboardPage);
