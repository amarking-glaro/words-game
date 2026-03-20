import React, { useEffect } from 'react';
import { RouterProvider } from 'react-router';
import { QueryClientProvider } from '@tanstack/react-query';
import { observer } from 'mobx-react-lite';
import { queryClient } from 'api/queryClient';
import { router } from 'config/router/router';
import { rootStore } from 'store/globals/root/RootStore';

rootStore.routerStore.setRouter(router as never);

const App: React.FC = () => {
  const { authStore } = rootStore;

  useEffect(() => {
    window.Telegram?.WebApp?.ready();
    window.Telegram?.WebApp?.expand();
    void authStore.init();
  }, [authStore]);

  if (!authStore.isReady) {
    return (
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', height: '100lvh', color: 'var(--color-text-secondary)' }}>
        Загрузка...
      </div>
    );
  }

  if (!authStore.token) {
    return (
      <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', height: '100lvh', gap: '12px', padding: '24px', textAlign: 'center' }}>
        <div style={{ fontSize: '48px' }}>✈️</div>
        <div style={{ color: 'var(--color-text)', fontSize: '18px', fontWeight: 600 }}>Открой приложение через Telegram</div>
        {authStore.error && (
          <div style={{ color: 'var(--color-error)', fontSize: '13px' }}>{authStore.error}</div>
        )}
      </div>
    );
  }

  return (
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={router} />
    </QueryClientProvider>
  );
};

export default observer(App);
