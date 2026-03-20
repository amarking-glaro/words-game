import React, { createContext, useContext } from 'react';
import type { ILocalStore } from 'store/interfaces/ILocalStore';

type TProviderProps<T> = {
  store: T;
  children: React.ReactNode;
};

export const createContextLocalStore = <T extends ILocalStore>(
  _StoreClass: new (...args: never[]) => T,
) => {
  const Context = createContext<T | null>(null);

  const Provider = ({ store, children }: TProviderProps<T>) => (
    <Context.Provider value={store}>{children}</Context.Provider>
  );

  const useStore = (): T => {
    const store = useContext(Context);
    if (!store) {
      throw new Error('Store not found in context. Wrap with Provider.');
    }
    return store;
  };

  return { Provider, useStore };
};
