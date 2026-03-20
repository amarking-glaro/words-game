import { makeObservable, observable, action } from 'mobx';

const TOKEN_KEY = 'tg_jwt';

export class AuthStore {
  token: string | null = null;
  isReady: boolean = false;
  error: string | null = null;

  constructor() {
    makeObservable(this, {
      token: observable,
      isReady: observable,
      error: observable,
      init: action,
      _setToken: action,
    });
    // restore persisted token
    this.token = sessionStorage.getItem(TOKEN_KEY);
  }

  _setToken(token: string) {
    this.token = token;
    sessionStorage.setItem(TOKEN_KEY, token);
  }

  async init() {
    const initData = window.Telegram?.WebApp?.initData ?? '';

    // Dev mode: no Telegram context — skip auth
    if (!initData) {
      this.isReady = true;
      return;
    }

    // Reuse cached token if present
    if (this.token) {
      this.isReady = true;
      return;
    }

    try {
      const res = await fetch('/auth', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'ngrok-skip-browser-warning': 'true',
        },
        body: JSON.stringify({ init_data: initData }),
      });
      if (!res.ok) throw new Error(`Auth failed: ${res.status}`);
      const data = (await res.json()) as { token: string };
      this._setToken(data.token);
    } catch (e) {
      this.error = e instanceof Error ? e.message : 'Auth error';
    } finally {
      this.isReady = true;
    }
  }
}
