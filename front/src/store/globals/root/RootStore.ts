import { ApiStore } from 'store/globals/api/ApiStore';
import { AuthStore } from 'store/globals/auth/AuthStore';
import { RouterStore } from 'store/globals/router/RouterStore';

export interface IRootStore {
  apiStore: ApiStore;
  authStore: AuthStore;
  routerStore: RouterStore;
}

class RootStore implements IRootStore {
  readonly apiStore: ApiStore;
  readonly authStore: AuthStore;
  readonly routerStore: RouterStore;

  constructor() {
    this.authStore = new AuthStore();
    this.apiStore = new ApiStore(this.authStore);
    this.routerStore = new RouterStore();
  }
}

export const rootStore = new RootStore();
