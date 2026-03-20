import { createBrowserRouter } from 'react-router';
import { ERoutePath } from './paths';

export const router = createBrowserRouter([
  {
    path: ERoutePath.HOME,
    lazy: async () => {
      const { HomePage } = await import('pages/HomePage');
      return { Component: HomePage };
    },
  },
  {
    path: ERoutePath.GAME_SETUP,
    lazy: async () => {
      const { GameSetupPage } = await import('pages/GameSetupPage');
      return { Component: GameSetupPage };
    },
  },
  {
    path: ERoutePath.FIND_OPPONENT,
    lazy: async () => {
      const { FindOpponentPage } = await import('pages/FindOpponentPage');
      return { Component: FindOpponentPage };
    },
  },
  {
    path: ERoutePath.WAITING_ROOM,
    lazy: async () => {
      const { WaitingRoomPage } = await import('pages/WaitingRoomPage');
      return { Component: WaitingRoomPage };
    },
  },
  {
    path: ERoutePath.GAME_OVER,
    lazy: async () => {
      const { GameOverPage } = await import('pages/GameOverPage');
      return { Component: GameOverPage };
    },
  },
  {
    path: ERoutePath.GAME,
    lazy: async () => {
      const { GamePage } = await import('pages/GamePage');
      return { Component: GamePage };
    },
  },
  {
    path: ERoutePath.LEADERBOARD,
    lazy: async () => {
      const { LeaderboardPage } = await import('pages/LeaderboardPage');
      return { Component: LeaderboardPage };
    },
  },
]);
