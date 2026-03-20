import { makeObservable, observable, action } from 'mobx';
import type { IRootStore } from 'store/globals/root/RootStore';
import type { ILocalStore } from 'store/interfaces/ILocalStore';
import { ENDPOINTS } from 'config/api/endpoints';
import { normalizeLeaderboardEntry } from 'entities/game/normalize';
import type { TLeaderboardEntryServer } from 'entities/game/server';
import type { TLeaderboardEntry } from 'entities/game/client';

type TPrivateFields = '_isLoading' | '_error';

export class LeaderboardStore implements ILocalStore {
  private _rootStore: IRootStore;

  entries: TLeaderboardEntry[] = [];
  private _isLoading: boolean = false;
  private _error: string | null = null;

  get isLoading() {
    return this._isLoading;
  }
  get error() {
    return this._error;
  }

  constructor(rootStore: IRootStore) {
    this._rootStore = rootStore;

    makeObservable<this, TPrivateFields>(this, {
      entries: observable,
      _isLoading: observable,
      _error: observable,
      loadLeaderboard: action,
    });

    void this.loadLeaderboard();
  }

  async loadLeaderboard() {
    this._isLoading = true;
    this._error = null;
    try {
      const ep = ENDPOINTS.getLeaderboard;
      const data = await this._rootStore.apiStore.fetch<TLeaderboardEntryServer[]>({
        method: ep.method,
        url: ep.url,
      });
      this.entries = data.map(normalizeLeaderboardEntry);
    } catch {
      this._error = 'Не удалось загрузить таблицу лидеров';
    } finally {
      this._isLoading = false;
    }
  }

  destroy() {}
}
