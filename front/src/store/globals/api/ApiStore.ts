import { makeAutoObservable } from 'mobx';
import type { AuthStore } from 'store/globals/auth/AuthStore';

type TFetchParams<TData = undefined> = {
  method: string;
  url: string;
  data?: TData;
};

export class ApiStore {
  private _authStore: AuthStore;

  constructor(authStore: AuthStore) {
    this._authStore = authStore;
    makeAutoObservable(this);
  }

  async fetch<TResponse, TData = undefined>({
    method,
    url,
    data,
  }: TFetchParams<TData>): Promise<TResponse> {
    const headers: Record<string, string> = {
      'Content-Type': 'application/json',
      'ngrok-skip-browser-warning': 'true',
    };

    if (this._authStore.token) {
      headers['Authorization'] = `Bearer ${this._authStore.token}`;
    }

    const isGet = method === 'GET';
    const queryString =
      isGet && data && typeof data === 'object'
        ? '?' + new URLSearchParams(data as Record<string, string>).toString()
        : '';

    const options: RequestInit = {
      method,
      headers,
      body: !isGet && data !== undefined ? JSON.stringify(data) : undefined,
    };

    const response = await fetch(url + queryString, options);

    if (!response.ok) {
      const errorBody = await response.json().catch(() => ({}));
      const err = new Error(
        (errorBody as { message?: string }).message ?? `HTTP ${response.status}`,
      );
      (err as Error & { status: number }).status = response.status;
      throw err;
    }

    if (response.status === 204) return undefined as TResponse;
    return response.json() as Promise<TResponse>;
  }
}
