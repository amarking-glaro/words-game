import { makeObservable, observable, action, computed } from 'mobx';
import type { IRootStore } from 'store/globals/root/RootStore';
import type { ILocalStore } from 'store/interfaces/ILocalStore';
import { ENDPOINTS } from 'config/api/endpoints';
import { ERoutePath } from 'config/router/paths';
import { normalizeGameDetail } from 'entities/game/normalize';
import type { TGameDetailServer } from 'entities/game/server';
import type { TGameDetail, TPlayer } from 'entities/game/client';

type TPrivateFields = '_isLoading';

export class GameOverStore implements ILocalStore {
  private _rootStore: IRootStore;

  gameId: number;
  game: TGameDetail | null = null;
  private _isLoading: boolean = false;

  get isLoading() {
    return this._isLoading;
  }

  get myTelegramId(): number {
    return window.Telegram?.WebApp?.initDataUnsafe?.user?.id ?? 0;
  }

  get winner(): TPlayer | null {
    if (!this.game?.winnerPlayerId) return null;
    return this.game.players.find((p) => p.playerId === this.game!.winnerPlayerId) ?? null;
  }

  get isWinner(): boolean {
    return this.winner?.telegramId === this.myTelegramId;
  }

  get sortedPlayers(): TPlayer[] {
    return [...(this.game?.players ?? [])].sort(
      (a, b) => Number(b.isActive) - Number(a.isActive),
    );
  }

  constructor(rootStore: IRootStore, gameId: number) {
    this._rootStore = rootStore;
    this.gameId = gameId;

    makeObservable<this, TPrivateFields>(this, {
      game: observable,
      _isLoading: observable,
      loadGame: action,
      winner: computed,
      isWinner: computed,
      sortedPlayers: computed,
    });

    void this.loadGame();
  }

  async loadGame() {
    this._isLoading = true;
    try {
      const ep = ENDPOINTS.getGame(this.gameId);
      const data = await this._rootStore.apiStore.fetch<TGameDetailServer>({
        method: ep.method,
        url: ep.url,
      });
      this.game = normalizeGameDetail(data);
    } finally {
      this._isLoading = false;
    }
  }

  playAgain() {
    this._rootStore.routerStore.push(ERoutePath.HOME);
  }

  destroy() {}
}
