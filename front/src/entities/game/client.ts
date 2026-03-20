import type { TGameMode, TGameStatus, TRoundStatus } from './server';

export type { TGameMode, TGameStatus, TRoundStatus };

export type TPlayer = {
  playerId: number;
  telegramId: number;
  username: string | null;
  firstname: string;
  turnOrder: number;
  isActive: boolean;
};

export type TWord = {
  wordId: number;
  word: string;
  voteResult: 'pending' | 'accepted' | 'rejected';
};

export type TRound = {
  roundId: number;
  currentPlayerId: number;
  word: TWord | null;
  startedAt: Date;
  deadlineAt: Date;
  status: TRoundStatus;
};

export type TGame = {
  gameId: number;
  chatId: number;
  status: TGameStatus;
  mode: TGameMode;
  createdAt: Date;
  winnerPlayerId: number | null;
};

export type TGameDetail = TGame & {
  players: TPlayer[];
  rounds: TRound[];
};

export type TLeaderboardEntry = {
  telegramId: number;
  firstname: string;
  username: string | null;
  wins: number;
  games: number;
  winRate: number;
  avgWordLen: number | null;
  totalWords: number;
};
