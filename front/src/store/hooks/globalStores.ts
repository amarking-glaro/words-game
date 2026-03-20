import { rootStore } from 'store/globals/root/RootStore';

export const useApiStore = () => rootStore.apiStore;
export const useRouterStore = () => rootStore.routerStore;
