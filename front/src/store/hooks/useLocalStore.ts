import { useEffect, useRef } from 'react';
import type { ILocalStore } from 'store/interfaces/ILocalStore';

export const useLocalStore = <T extends ILocalStore>(factory: () => T): T => {
  const ref = useRef<T | null>(null);

  if (ref.current === null) {
    ref.current = factory();
  }

  useEffect(() => {
    return () => {
      ref.current?.destroy();
    };
  }, []);

  return ref.current;
};
