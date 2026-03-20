import { makeObservable, observable, action } from 'mobx';
import type { IRootStore } from 'store/globals/root/RootStore';
import type { ILocalStore } from 'store/interfaces/ILocalStore';
import type { TGameMode } from 'entities/game/client';
import { ENDPOINTS } from 'config/api/endpoints';
import { buildPath } from 'config/router/paths';
import type {
  TGameCreateResponseServer,
  TGameStartResponseServer,
} from 'entities/game/server';

export type TLanguage = 'ru' | 'en' | 'es' | 'pt';

type TPrivateFields = '_isLoading' | '_error';

export class GameSetupStore implements ILocalStore {
  private _rootStore: IRootStore;

  mode: TGameMode = 'solo';
  language: TLanguage = 'ru';
  answerDelay: number = 30;
  timeDecrement: number = 0;

  private _isLoading: boolean = false;
  private _error: string | null = null;

  get isLoading() {
    return this._isLoading;
  }
  get error() {
    return this._error;
  }

  private get _tgUser() {
    return window.Telegram?.WebApp?.initDataUnsafe?.user;
  }

  private get _chatId(): number {
    return this._tgUser?.id ?? 0;
  }

  constructor(rootStore: IRootStore, initialMode: TGameMode = 'solo') {
    this._rootStore = rootStore;
    this.mode = initialMode;

    makeObservable<this, TPrivateFields>(this, {
      mode: observable,
      language: observable,
      answerDelay: observable,
      timeDecrement: observable,
      _isLoading: observable,
      _error: observable,
      setMode: action,
      setLanguage: action,
      setAnswerDelay: action,
      setTimeDecrement: action,
      startGame: action,
    });
  }

  setMode(mode: TGameMode) {
    this.mode = mode;
  }
  setLanguage(lang: TLanguage) {
    this.language = lang;
  }
  setAnswerDelay(v: number) {
    this.answerDelay = v;
  }
  setTimeDecrement(v: number) {
    this.timeDecrement = v;
  }

  async startGame() {
    this._isLoading = true;
    this._error = null;
    try {
      const endpoint = ENDPOINTS.createGame;

      if (this.mode === 'solo') {
        const res = await this._rootStore.apiStore.fetch<TGameStartResponseServer, object>({
          method: endpoint.method,
          url: endpoint.url,
          data: {
            chat_id: this._chatId,
            chat_type: 'private',
            mode: 'solo',
            language: this.language,
            time_decrement: this.timeDecrement,
          },
        });
        this._rootStore.routerStore.push(buildPath.game(res.game_id));
      } else {
        const res = await this._rootStore.apiStore.fetch<TGameCreateResponseServer, object>({
          method: endpoint.method,
          url: endpoint.url,
          data: {
            chat_id: this._chatId,
            chat_type: 'private',
            mode: 'duel',
            language: this.language,
            time_decrement: this.timeDecrement,
          },
        });
        this._rootStore.routerStore.push('/duel/find?game_id=' + res.game_id);
      }
    } catch (e) {
      this._error = e instanceof Error ? e.message : 'Ошибка создания игры';
    } finally {
      this._isLoading = false;
    }
  }

  destroy() {}
}
