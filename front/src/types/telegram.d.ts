interface Window {
  Telegram?: {
    WebApp?: {
      initData: string;
      initDataUnsafe?: {
        user?: {
          id: number;
          first_name: string;
          username?: string;
        };
      };
      close: () => void;
      expand: () => void;
      ready: () => void;
    };
  };
}
