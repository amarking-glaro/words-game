import React from 'react';
import { observer } from 'mobx-react-lite';
import { useSearchParams } from 'react-router';
import { useRootStore } from 'store/hooks/useRootStore';
import { useLocalStore } from 'store/hooks/useLocalStore';
import { useRouterStore } from 'store/hooks/globalStores';
import { FindOpponentStore } from './FindOpponentStore';
import s from './FindOpponentPage.module.css';

const FindOpponentPage: React.FC = () => {
  const rootStore = useRootStore();
  const router = useRouterStore();
  const [searchParams] = useSearchParams();
  const gameId = Number(searchParams.get('game_id') ?? 0);

  const store = useLocalStore(() => new FindOpponentStore(rootStore, gameId));

  return (
    <div className={s.root}>
      <div className={s.header}>
        <button className={s.back} onClick={() => router.goBack()}>
          ← Назад
        </button>
        <h2 className={s.title}>Найти соперника</h2>
      </div>

      <div className={s.section}>
        <p className={s.sectionTitle}>Поиск по имени пользователя</p>
        <div className={s.searchRow}>
          <input
            className={s.input}
            type="text"
            placeholder="@username"
            value={store.searchUsername}
            onChange={(e) => store.setSearchUsername(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && store.searchUser()}
          />
          <button
            className={s.searchBtn}
            onClick={() => store.searchUser()}
            disabled={store.isLoading || !store.searchUsername.trim()}
          >
            Найти
          </button>
        </div>

        {store.foundUserName && (
          <div className={s.found}>
            <span>👤 {store.foundUserName}</span>
            <button
              className={s.inviteBtn}
              onClick={() => store.sendInvite()}
              disabled={store.isLoading}
            >
              {store.isLoading ? 'Отправка...' : 'Вызвать на дуэль ⚔️'}
            </button>
          </div>
        )}

        {store.error && <div className={s.error}>{store.error}</div>}
      </div>

      <div className={s.divider}>или</div>

      <div className={s.section}>
        <p className={s.sectionTitle}>Поделиться ссылкой</p>
        <p className={s.hint}>
          Отправь ссылку другу — он откроет Mini App и автоматически присоединится к игре.
        </p>
        <button
          className={s.copyBtn}
          onClick={() => {
            const link = `https://t.me/YourBotName/app?startapp=duel_${gameId}`;
            void navigator.clipboard.writeText(link);
          }}
        >
          📋 Скопировать ссылку
        </button>
      </div>
    </div>
  );
};

export { FindOpponentPage };
export default observer(FindOpponentPage);
