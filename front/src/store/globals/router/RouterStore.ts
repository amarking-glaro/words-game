import { makeAutoObservable } from 'mobx';

type TRouter = {
  navigate: (to: string | number, opts?: { replace?: boolean }) => void;
};

export class RouterStore {
  private _router: TRouter | null = null;

  constructor() {
    makeAutoObservable(this);
  }

  setRouter(r: TRouter) {
    this._router = r;
  }

  push(path: string) {
    this._router?.navigate(path);
  }

  replace(path: string) {
    this._router?.navigate(path, { replace: true });
  }

  goBack() {
    this._router?.navigate(-1);
  }
}
