import { makeObservable, observable, action } from 'mobx';
import type { IRootStore } from 'store/globals/root/RootStore';
import type { ILocalStore } from 'store/interfaces/ILocalStore';
import { ENDPOINTS } from 'config/api/endpoints';
import { buildPath } from 'config/router/paths';
import { normalizeGameDetail } from 'entities/game/normalize';
import type { TGameDetailServer } from 'entities/game/server';
import type { TGameDetail } from 'entities/game/client';

type TPrivateFields = '_isLoading' | '_error' | '_pollTimer';

export class WaitingRoomStore implements ILocalStore {
  private _rootStore: IRootStore;

  gameId: number;
  game: TGameDetail | null = null;

  private _isLoading: boolean = false;
  private _error: string | null = null;
  private _pollTimer: ReturnType<typeof setInterval> | null = null;

  get isLoading() {
    return this._isLoading;
  }
  get error() {
    return this._error;
  }

  constructor(rootStore: IRootStore, gameId: number) {
    this._rootStore = rootStore;
    this.gameId = gameId;

    makeObservable<this, TPrivateFields>(this, {
      game: observable,
      _isLoading: observable,
      _error: observable,
      _pollTimer: observable,
      loadGame: action,
      startGame: action,
    });

    void this.loadGame();
    this._pollTimer = setInterval(() => void this.loadGame(), 3000);
  }

  async loadGame() {
    try {
      const ep = ENDPOINTS.getGame(this.gameId);
      const data = await this._rootStore.apiStore.fetch<TGameDetailServer>({
        method: ep.method,
        url: ep.url,
      });
      this.game = normalizeGameDetail(data);

      if (this.game.status === 'answering') {
        this._rootStore.routerStore.replace(buildPath.game(this.gameId));
      }
    } catch {
      this._error = 'Ошибка загрузки игры';
    }
  }

  async startGame() {
    this._isLoading = true;
    this._error = null;
    try {
      const ep = ENDPOINTS.startGame(this.gameId);
      await this._rootStore.apiStore.fetch({ method: ep.method, url: ep.url });
      this._rootStore.routerStore.push(buildPath.game(this.gameId));
    } catch (e) {
      this._error = e instanceof Error ? e.message : 'Ошибка старта';
    } finally {
      this._isLoading = false;
    }
  }

  destroy() {
    if (this._pollTimer !== null) {
      clearInterval(this._pollTimer);
    }
  }
}
