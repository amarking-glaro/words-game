import { rootStore, type IRootStore } from 'store/globals/root/RootStore';

export const useRootStore = (): IRootStore => rootStore;
