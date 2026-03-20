export const QUERY_KEYS = {
  games: () => ['games'] as const,
  game: (id: number) => ['games', id] as const,
  leaderboard: () => ['leaderboard'] as const,
  searchUser: (username: string) => ['users', 'search', username] as const,
};

export const MUTATION_KEYS = {
  createGame: () => ['createGame'] as const,
  joinGame: () => ['joinGame'] as const,
  startGame: () => ['startGame'] as const,
  stopGame: () => ['stopGame'] as const,
  submitWord: () => ['submitWord'] as const,
  vote: () => ['vote'] as const,
  updateRules: () => ['updateRules'] as const,
  createDuelInvite: () => ['createDuelInvite'] as const,
  acceptDuelInvite: () => ['acceptDuelInvite'] as const,
};
