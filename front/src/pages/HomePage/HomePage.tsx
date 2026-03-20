import React from 'react';
import { observer } from 'mobx-react-lite';
import { useRouterStore } from 'store/hooks/globalStores';
import { ERoutePath } from 'config/router/paths';
import s from './HomePage.module.css';

const HomePage: React.FC = () => {
  const router = useRouterStore();

  const handleSolo = () => {
    router.push(ERoutePath.GAME_SETUP + '?mode=solo');
  };

  const handleDuel = () => {
    router.push(ERoutePath.GAME_SETUP + '?mode=duel');
  };

  const handleLeaderboard = () => {
    router.push(ERoutePath.LEADERBOARD);
  };

  return (
    <div className={s.root}>
      <div className={s.header}>
        <div className={s.logo}>🔤</div>
        <h1 className={s.title}>Игра в слова</h1>
        <p className={s.subtitle}>Составляй слова, побеждай соперников</p>
      </div>

      <div className={s.modes}>
        <button className={s.modeCard} onClick={handleSolo}>
          <span className={s.modeIcon}>🤖</span>
          <span className={s.modeName}>Соло</span>
          <span className={s.modeDesc}>Играй против компьютера</span>
        </button>

        <button className={s.modeCard} onClick={handleDuel}>
          <span className={s.modeIcon}>⚔️</span>
          <span className={s.modeName}>Дуэль</span>
          <span className={s.modeDesc}>Вызови друга на поединок</span>
        </button>
      </div>

      <button className={s.leaderboardBtn} onClick={handleLeaderboard}>
        🏆 Таблица лидеров
      </button>
    </div>
  );
};

export { HomePage };
export default observer(HomePage);
