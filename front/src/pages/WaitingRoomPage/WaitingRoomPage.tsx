import React from 'react';
import { observer } from 'mobx-react-lite';
import { useParams } from 'react-router';
import { useRootStore } from 'store/hooks/useRootStore';
import { useLocalStore } from 'store/hooks/useLocalStore';
import { WaitingRoomStore } from './WaitingRoomStore';
import s from './WaitingRoomPage.module.css';

const WaitingRoomPage: React.FC = () => {
  const rootStore = useRootStore();
  const { id } = useParams<{ id: string }>();
  const store = useLocalStore(() => new WaitingRoomStore(rootStore, Number(id)));

  const canStart = (store.game?.players.length ?? 0) >= 2;

  return (
    <div className={s.root}>
      <div className={s.icon}>⏳</div>
      <h2 className={s.title}>Ожидание соперника</h2>
      <p className={s.subtitle}>Приглашение отправлено. Ждём, когда соперник примет вызов.</p>

      <div className={s.players}>
        <p className={s.playersLabel}>Игроки в комнате:</p>
        {store.game?.players.map((p) => (
          <div key={p.playerId} className={s.playerRow}>
            <span className={s.playerDot} />
            <span>{p.firstname}</span>
          </div>
        ))}
        {!store.game && <div className={s.loading}>Загрузка...</div>}
      </div>

      {store.error && <div className={s.error}>{store.error}</div>}

      {canStart && (
        <button
          className={s.startBtn}
          onClick={() => store.startGame()}
          disabled={store.isLoading}
        >
          {store.isLoading ? 'Запуск...' : '▶ Начать игру'}
        </button>
      )}
    </div>
  );
};

export { WaitingRoomPage };
export default observer(WaitingRoomPage);
