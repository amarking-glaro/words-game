import type {
  TGameDetailServer,
  TGameServerItem,
  TLeaderboardEntryServer,
  TPlayerServer,
  TRoundServer,
  TWordServer,
} from './server';
import type { TGame, TGameDetail, TLeaderboardEntry, TPlayer, TRound, TWord } from './client';

export const normalizePlayer = (s: TPlayerServer): TPlayer => ({
  playerId: s.player_id,
  telegramId: s.telegram_id,
  username: s.username,
  firstname: s.firstname,
  turnOrder: s.turn_order,
  isActive: s.is_active,
});

export const normalizeWord = (s: TWordServer): TWord => ({
  wordId: s.word_id,
  word: s.word,
  voteResult: s.vote_result,
});

export const normalizeRound = (s: TRoundServer): TRound => ({
  roundId: s.round_id,
  currentPlayerId: s.current_player_id,
  word: s.word ? normalizeWord(s.word) : null,
  startedAt: new Date(s.started_at),
  deadlineAt: new Date(s.deadline_at),
  status: s.status,
});

export const normalizeGame = (s: TGameServerItem): TGame => ({
  gameId: s.game_id,
  chatId: s.chat_id,
  status: s.status,
  mode: s.mode,
  createdAt: new Date(s.created_at),
  winnerPlayerId: s.winner_player_id,
});

export const normalizeGameDetail = (s: TGameDetailServer): TGameDetail => ({
  ...normalizeGame(s),
  players: s.players.map(normalizePlayer),
  rounds: s.rounds.map(normalizeRound),
});

export const normalizeLeaderboardEntry = (s: TLeaderboardEntryServer): TLeaderboardEntry => ({
  telegramId: s.telegram_id,
  firstname: s.firstname,
  username: s.username,
  wins: s.wins,
  games: s.games,
  winRate: s.win_rate,
  avgWordLen: s.avg_word_len,
  totalWords: s.total_words,
});
