export const ERoutePath = {
  HOME: '/',
  GAME_SETUP: '/setup',
  FIND_OPPONENT: '/duel/find',
  WAITING_ROOM: '/games/:id/waiting',
  GAME: '/games/:id',
  GAME_OVER: '/games/:id/result',
  LEADERBOARD: '/leaderboard',
} as const;

export type ERoutePath = (typeof ERoutePath)[keyof typeof ERoutePath];

export const buildPath = {
  waitingRoom: (id: number) => `/games/${id}/waiting`,
  game: (id: number) => `/games/${id}`,
  gameOver: (id: number) => `/games/${id}/result`,
};
