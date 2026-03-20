import { makeObservable, observable, action, computed } from 'mobx';
import type { IRootStore } from 'store/globals/root/RootStore';
import type { ILocalStore } from 'store/interfaces/ILocalStore';
import { ENDPOINTS } from 'config/api/endpoints';
import { buildPath } from 'config/router/paths';
import { normalizeGameDetail } from 'entities/game/normalize';
import type { TGameDetailServer, TWordSubmitResponseServer } from 'entities/game/server';
import type { TGameDetail, TPlayer, TRound } from 'entities/game/client';

type TPrivateFields =
  | '_isSubmitting'
  | '_submitError'
  | '_pollTimer'
  | '_tickTimer'
  | '_secondsLeft'
  | '_updateTimer'
  | '_roundStartMs';

export class GameStore implements ILocalStore {
  private _rootStore: IRootStore;

  gameId: number;
  game: TGameDetail | null = null;
  word: string = '';
  lastResult: string | null = null;

  private _isSubmitting: boolean = false;
  private _submitError: string | null = null;
  private _pollTimer: ReturnType<typeof setInterval> | null = null;
  private _tickTimer: ReturnType<typeof setInterval> | null = null;
  private _secondsLeft: number = 0;
  private _roundStartMs: number = 0;

  get isSubmitting() {
    return this._isSubmitting;
  }
  get submitError() {
    return this._submitError;
  }
  get secondsLeft() {
    return this._secondsLeft;
  }

  /** Текущий активный раунд (последний не завершённый) */
  get currentRound(): TRound | null {
    if (!this.game) return null;
    const active = this.game.rounds
      .slice()
      .reverse()
      .find((r) => r.status === 'waiting_word' || r.status === 'voting');
    return active ?? null;
  }

  get currentPlayer(): TPlayer | null {
    const round = this.currentRound;
    if (!round || !this.game) return null;
    return this.game.players.find((p) => p.playerId === round.currentPlayerId) ?? null;
  }

  get myTelegramId(): number {
    return window.Telegram?.WebApp?.initDataUnsafe?.user?.id ?? 0;
  }

  get isMyTurn(): boolean {
    return this.currentPlayer?.telegramId === this.myTelegramId;
  }

  get requiredLetter(): string {
    const lastWord = this.currentRound?.word?.word ?? null;
    if (!lastWord) return '';
    const soft = ['ъ', 'ы', 'ь'];
    for (let i = lastWord.length - 1; i >= 0; i--) {
      const ch = lastWord[i].toLowerCase();
      if (!soft.includes(ch)) return ch.toUpperCase();
    }
    return '';
  }

  get activePlayers(): TPlayer[] {
    return this.game?.players.filter((p) => p.isActive) ?? [];
  }

  /** Принятые слова из завершённых раундов */
  get usedWords(): string[] {
    return (this.game?.rounds ?? [])
      .filter((r) => r.word?.voteResult === 'accepted')
      .map((r) => r.word!.word);
  }

  constructor(rootStore: IRootStore, gameId: number) {
    this._rootStore = rootStore;
    this.gameId = gameId;

    makeObservable<this, TPrivateFields>(this, {
      game: observable,
      word: observable,
      lastResult: observable,
      _isSubmitting: observable,
      _submitError: observable,
      _secondsLeft: observable,
      _pollTimer: observable,
      _tickTimer: observable,
      _roundStartMs: observable,
      setWord: action,
      submitWord: action,
      loadGame: action,
      _updateTimer: action,
      currentRound: computed,
      currentPlayer: computed,
      isMyTurn: computed,
      requiredLetter: computed,
      activePlayers: computed,
      usedWords: computed,
    });

    void this.loadGame();
    this._pollTimer = setInterval(() => void this.loadGame(), 2000);
    this._tickTimer = setInterval(() => this._updateTimer(), 1000);
  }

  setWord(v: string) {
    this.word = v;
    this._submitError = null;
  }

  private _updateTimer() {
    const deadline = this.currentRound?.deadlineAt;
    if (!deadline) {
      this._secondsLeft = 0;
      return;
    }
    this._secondsLeft = Math.max(0, Math.floor((deadline.getTime() - Date.now()) / 1000));
  }

  async loadGame() {
    try {
      const ep = ENDPOINTS.getGame(this.gameId);
      const data = await this._rootStore.apiStore.fetch<TGameDetailServer>({
        method: ep.method,
        url: ep.url,
      });
      const prev = this.currentRound?.roundId;
      this.game = normalizeGameDetail(data);
      this._updateTimer();

      // Если раунд сменился — зафиксируем начало для response_time_ms
      const next = this.currentRound?.roundId;
      if (next && next !== prev) {
        this._roundStartMs = Date.now();
      }

      if (this.game.status === 'finished') {
        this._rootStore.routerStore.replace(buildPath.gameOver(this.gameId));
      }
    } catch {
      // silently keep stale data
    }
  }

  async submitWord() {
    if (!this.word.trim() || this._isSubmitting) return;
    this._isSubmitting = true;
    this._submitError = null;
    const responseTimeMs = this._roundStartMs
      ? Math.max(1, Date.now() - this._roundStartMs)
      : 1000;
    try {
      const ep = ENDPOINTS.submitWord(this.gameId);
      const res = await this._rootStore.apiStore.fetch<
        TWordSubmitResponseServer,
        { word: string; response_time_ms: number }
      >({
        method: ep.method,
        url: ep.url,
        data: { word: this.word.trim(), response_time_ms: responseTimeMs },
      });

      if (res.status === 'invalid_word') {
        const secs = res.time_remaining_ms ? Math.ceil(res.time_remaining_ms / 1000) : null;
        this._submitError = secs
          ? `Слово не принято. Осталось ${secs} сек — попробуй ещё раз.`
          : 'Слово не принято.';
      } else {
        this.word = '';
        this.lastResult = res.status === 'accepted' ? '✅ Принято!' : '📨 На голосовании';
        setTimeout(() => {
          this.lastResult = null;
        }, 2000);
        await this.loadGame();
      }
    } catch (e) {
      this._submitError = e instanceof Error ? e.message : 'Ошибка отправки';
    } finally {
      this._isSubmitting = false;
    }
  }

  async stopGame() {
    try {
      const ep = ENDPOINTS.stopGame(this.gameId);
      await this._rootStore.apiStore.fetch({ method: ep.method, url: ep.url });
    } catch {
      // ignore
    }
  }

  destroy() {
    if (this._pollTimer !== null) clearInterval(this._pollTimer);
    if (this._tickTimer !== null) clearInterval(this._tickTimer);
  }
}
