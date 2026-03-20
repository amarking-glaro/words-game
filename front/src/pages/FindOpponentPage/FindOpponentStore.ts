import { makeObservable, observable, action } from 'mobx';
import type { IRootStore } from 'store/globals/root/RootStore';
import type { ILocalStore } from 'store/interfaces/ILocalStore';
import { ENDPOINTS } from 'config/api/endpoints';
import { buildPath } from 'config/router/paths';
import type { TDuelInviteResponseServer } from 'entities/game/server';

type TPrivateFields = '_isLoading' | '_error' | '_inviteSent';

export class FindOpponentStore implements ILocalStore {
  private _rootStore: IRootStore;

  gameId: number = 0;
  searchUsername: string = '';
  foundUserId: number | null = null;
  foundUserName: string | null = null;

  private _isLoading: boolean = false;
  private _error: string | null = null;
  private _inviteSent: boolean = false;

  get isLoading() {
    return this._isLoading;
  }
  get error() {
    return this._error;
  }
  get inviteSent() {
    return this._inviteSent;
  }

  constructor(rootStore: IRootStore, gameId: number) {
    this._rootStore = rootStore;
    this.gameId = gameId;

    makeObservable<this, TPrivateFields>(this, {
      gameId: observable,
      searchUsername: observable,
      foundUserId: observable,
      foundUserName: observable,
      _isLoading: observable,
      _error: observable,
      _inviteSent: observable,
      setSearchUsername: action,
      searchUser: action,
      sendInvite: action,
    });
  }

  setSearchUsername(v: string) {
    this.searchUsername = v;
    this.foundUserId = null;
    this.foundUserName = null;
    this._error = null;
  }

  async searchUser() {
    if (!this.searchUsername.trim()) return;
    this._isLoading = true;
    this._error = null;
    try {
      const ep = ENDPOINTS.searchUser;
      const result = await this._rootStore.apiStore.fetch<
        { telegram_id: number; firstname: string } | null,
        Record<string, string>
      >({
        method: ep.method,
        url: ep.url,
        data: { username: this.searchUsername.trim() },
      });
      if (result) {
        this.foundUserId = result.telegram_id;
        this.foundUserName = result.firstname;
      } else {
        this._error = 'Пользователь не найден';
      }
    } catch {
      this._error = 'Ошибка поиска';
    } finally {
      this._isLoading = false;
    }
  }

  async sendInvite() {
    if (!this.foundUserId) return;
    this._isLoading = true;
    this._error = null;
    try {
      const ep = ENDPOINTS.createDuelInvite;
      await this._rootStore.apiStore.fetch<TDuelInviteResponseServer, object>({
        method: ep.method,
        url: ep.url,
        data: {
          game_id: this.gameId,
          invitee_telegram_id: this.foundUserId,
        },
      });
      this._inviteSent = true;
      this._rootStore.routerStore.push(buildPath.waitingRoom(this.gameId));
    } catch {
      this._error = 'Не удалось отправить приглашение';
    } finally {
      this._isLoading = false;
    }
  }

  destroy() {}
}
