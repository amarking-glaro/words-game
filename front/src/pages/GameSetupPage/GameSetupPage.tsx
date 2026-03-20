import React from 'react';
import { observer } from 'mobx-react-lite';
import { useSearchParams } from 'react-router';
import { useRootStore } from 'store/hooks/useRootStore';
import { useLocalStore } from 'store/hooks/useLocalStore';
import { useRouterStore } from 'store/hooks/globalStores';
import { GameSetupStore } from './GameSetupStore';
import type { TLanguage } from './GameSetupStore';
import type { TGameMode } from 'entities/game/client';
import s from './GameSetupPage.module.css';

const LANGUAGES: { value: TLanguage; label: string }[] = [
  { value: 'ru', label: '🇷🇺 Русский' },
  { value: 'en', label: '🇬🇧 English' },
  { value: 'es', label: '🇪🇸 Español' },
  { value: 'pt', label: '🇧🇷 Português' },
];

const GameSetupPage: React.FC = () => {
  const rootStore = useRootStore();
  const router = useRouterStore();
  const [searchParams] = useSearchParams();
  const initialMode = (searchParams.get('mode') ?? 'solo') as TGameMode;

  const store = useLocalStore(() => new GameSetupStore(rootStore, initialMode));

  return (
    <div className={s.root}>
      <div className={s.header}>
        <button className={s.back} onClick={() => router.goBack()}>
          ← Назад
        </button>
        <h2 className={s.title}>Настройки игры</h2>
      </div>

      <div className={s.form}>
        <div className={s.field}>
          <label className={s.label}>Язык</label>
          <div className={s.options}>
            {LANGUAGES.map((l) => (
              <button
                key={l.value}
                className={`${s.option} ${store.language === l.value ? s.option_active : ''}`}
                onClick={() => store.setLanguage(l.value)}
              >
                {l.label}
              </button>
            ))}
          </div>
        </div>

        <div className={s.field}>
          <label className={s.label}>Время на ответ: {store.answerDelay} сек</label>
          <input
            type="range"
            min={10}
            max={120}
            step={5}
            value={store.answerDelay}
            onChange={(e) => store.setAnswerDelay(Number(e.target.value))}
            className={s.slider}
          />
        </div>

        <div className={s.field}>
          <label className={s.label}>
            Уменьшение времени: {store.timeDecrement} сек/раунд
          </label>
          <input
            type="range"
            min={0}
            max={10}
            step={1}
            value={store.timeDecrement}
            onChange={(e) => store.setTimeDecrement(Number(e.target.value))}
            className={s.slider}
          />
          <span className={s.hint}>Каждый раунд время уменьшается на это значение</span>
        </div>

        {store.error && <div className={s.error}>{store.error}</div>}

        <button
          className={s.startBtn}
          onClick={() => store.startGame()}
          disabled={store.isLoading}
        >
          {store.isLoading ? 'Создание...' : store.mode === 'solo' ? '▶ Начать игру' : '⚔️ Найти соперника'}
        </button>
      </div>
    </div>
  );
};

export { GameSetupPage };
export default observer(GameSetupPage);
