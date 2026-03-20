export type TGameMode = 'group' | 'solo' | 'duel';
export type TGameStatus = 'waiting' | 'answering' | 'voting' | 'paused' | 'finished';
export type TRoundStatus = 'waiting_word' | 'voting' | 'timeout' | 'done';

export type TGameServerItem = {
  game_id: number;
  chat_id: number;
  status: TGameStatus;
  mode: TGameMode;
  created_at: string;
  winner_player_id: number | null;
};

export type TPlayerServer = {
  player_id: number;
  telegram_id: number;
  username: string | null;
  firstname: string;
  turn_order: number;
  is_active: boolean;
};

export type TWordServer = {
  word_id: number;
  word: string;
  vote_result: 'pending' | 'accepted' | 'rejected';
  submitted_at: string;
  response_time_ms: number | null;
};

export type TRoundServer = {
  round_id: number;
  current_player_id: number;
  word: TWordServer | null;
  started_at: string;
  deadline_at: string;
  status: TRoundStatus;
};

export type TGameDetailServer = TGameServerItem & {
  players: TPlayerServer[];
  rounds: TRoundServer[];
};

// POST /games solo response
export type TGameStartResponseServer = {
  game_id: number;
  chat_id: number;
  player_ids: number[];
  first_round_id: number;
  first_telegram_id: number;
  deadline_at: string;
};

// POST /games non-solo response
export type TGameCreateResponseServer = {
  game_id: number;
  chat_id: number;
  telegram_id: number;
};

export type TWordSubmitResponseServer = {
  status: 'accepted' | 'voting' | 'invalid_word';
  word_id?: number;
  word?: string;
  time_remaining_ms?: number;
};

export type TLeaderboardEntryServer = {
  telegram_id: number;
  firstname: string;
  username: string | null;
  wins: number;
  games: number;
  win_rate: number;
  avg_word_len: number | null;
  total_words: number;
};

export type TDuelInviteResponseServer = {
  invite_id: number;
  token: string;
  game_id: number;
};
