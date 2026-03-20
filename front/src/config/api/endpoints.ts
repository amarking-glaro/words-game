import { API_URL } from './apiUrl';

type TMethod = 'GET' | 'POST' | 'PUT' | 'DELETE' | 'PATCH';

type TEndpoint = {
  method: TMethod;
  url: string;
};

const createApiEndpoint = (path: string, method: TMethod): TEndpoint => ({
  method,
  url: `${API_URL}${path}`,
});

export const ENDPOINTS = {
  // Games
  getGames: createApiEndpoint('/games', 'GET'),
  createGame: createApiEndpoint('/games', 'POST'),
  getGame: (id: number) => createApiEndpoint(`/games/${id}`, 'GET'),
  joinGame: (id: number) => createApiEndpoint(`/games/${id}/join`, 'POST'),
  startGame: (id: number) => createApiEndpoint(`/games/${id}/start`, 'POST'),
  stopGame: (id: number) => createApiEndpoint(`/games/${id}/stop`, 'POST'),
  submitWord: (id: number) => createApiEndpoint(`/games/${id}/words`, 'POST'),
  vote: (id: number) => createApiEndpoint(`/games/${id}/votes`, 'POST'),

  // Rules
  getRules: (chatId: number) => createApiEndpoint(`/chats/${chatId}/rules`, 'GET'),
  updateRules: (chatId: number) => createApiEndpoint(`/chats/${chatId}/rules`, 'PUT'),

  // Leaderboard
  getLeaderboard: createApiEndpoint('/leaderboard', 'GET'),

  // Users
  searchUser: createApiEndpoint('/users/search', 'GET'),

  // Duels
  createDuelInvite: createApiEndpoint('/duels/invite', 'POST'),
  acceptDuelInvite: (token: string) =>
    createApiEndpoint(`/duels/invite/${token}/accept`, 'POST'),
} as const;
