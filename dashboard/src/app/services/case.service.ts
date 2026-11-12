import { HttpClient, HttpErrorResponse, HttpParams } from '@angular/common/http';
import { Injectable, computed, inject, signal } from '@angular/core';
import { Observable, forkJoin, shareReplay, tap } from 'rxjs';

import { API_BASE_URL } from '../api.config';
import { Case, CaseState, DecisionLabel, Explanation, ReviewRequest } from '../models/case.model';
import { Stats } from '../models/stats.model';
import { apiErrorText } from './api-error';

export interface CaseFilters {
  state: CaseState | 'all';
  decision: DecisionLabel | null;
  domain: string | null;
  rule: string | null;
}

export const DEFAULT_FILTERS: CaseFilters = {
  state: 'pending',
  decision: null,
  domain: null,
  rule: null,
};

/** The agent's cases, read from the oversight API; nothing here is invented. */
@Injectable({ providedIn: 'root' })
export class CaseService {
  private readonly http = inject(HttpClient);
  private readonly baseUrl = inject(API_BASE_URL);

  private readonly _filters = signal<CaseFilters>(DEFAULT_FILTERS);
  private readonly _cases = signal<Case[]>([]);
  private readonly _allCases = signal<Case[]>([]);
  private readonly _loading = signal(false);
  private readonly _error = signal<string | null>(null);
  private readonly _selectedId = signal<number | null>(null);
  private readonly _stats = signal<Stats | null>(null);
  private readonly _statsError = signal<string | null>(null);
  private readonly _lastUpdated = signal<Date | null>(null);
  private readonly _editing = signal(false);
  // The snapshot never changes once the case exists, so one request per case is enough.
  private readonly explanations = new Map<number, Observable<Explanation>>();

  readonly filters = this._filters.asReadonly();
  /** The cases matching the filters (the queue). */
  readonly cases = this._cases.asReadonly();
  /** Every case, unfiltered (the KPI strip and the alert banner). */
  readonly allCases = this._allCases.asReadonly();
  readonly loading = this._loading.asReadonly();
  readonly error = this._error.asReadonly();
  readonly selectedId = this._selectedId.asReadonly();
  /** The API's figures over the whole store (GET /stats); null until they arrive. */
  readonly stats = this._stats.asReadonly();
  readonly statsError = this._statsError.asReadonly();
  /** When the case lists last arrived from the API. */
  readonly lastUpdated = this._lastUpdated.asReadonly();
  /** True while a reviewer has an unsent review in hand; automatic reloads wait. */
  readonly editing = this._editing.asReadonly();
  readonly selected = computed(
    () => this._allCases().find((c) => c.id === this._selectedId()) ?? null,
  );

  setFilters(change: Partial<CaseFilters>): void {
    this._filters.update((f) => ({ ...f, ...change }));
    this.load();
  }

  setEditing(editing: boolean): void {
    this._editing.set(editing);
  }

  /** An automatic reload: skipped while a load runs or a reviewer is mid-review. */
  refreshIfIdle(): boolean {
    if (this._loading() || this._editing()) return false;
    this.load();
    return true;
  }

  select(id: number | null): void {
    this._selectedId.set(id);
  }

  load(): void {
    this.loadStats();
    this._loading.set(true);
    this._error.set(null);
    forkJoin({
      filtered: this.http.get<Case[]>(`${this.baseUrl}/cases`, { params: this.params() }),
      all: this.http.get<Case[]>(`${this.baseUrl}/cases`),
    }).subscribe({
      next: ({ filtered, all }) => {
        this._cases.set(filtered);
        this._allCases.set(all);
        this._error.set(null);
        this._loading.set(false);
        this._lastUpdated.set(new Date());
      },
      error: (err: HttpErrorResponse) => {
        this._cases.set([]);
        this._allCases.set([]);
        this._error.set(this.describe(err));
        this._loading.set(false);
      },
    });
  }

  /** The figures are read on their own, so a failure here never empties the queue. */
  private loadStats(): void {
    this.http.get<Stats>(`${this.baseUrl}/stats`).subscribe({
      next: (stats) => {
        this._stats.set(stats);
        this._statsError.set(null);
      },
      error: (err: HttpErrorResponse) => {
        this._stats.set(null);
        this._statsError.set(this.describe(err));
      },
    });
  }

  /** The explanation shown when the case was created; a failed request is not cached. */
  explanation(id: number): Observable<Explanation> {
    let cached = this.explanations.get(id);
    if (!cached) {
      cached = this.http.get<Explanation>(`${this.baseUrl}/cases/${id}/explanation`).pipe(
        tap({ error: () => this.explanations.delete(id) }),
        shareReplay(1),
      );
      this.explanations.set(id, cached);
    }
    return cached;
  }

  /** Record a review; the API decides whether it is allowed. On success the lists reload. */
  review(id: number, request: ReviewRequest): Observable<Case> {
    return this.http.post<Case>(`${this.baseUrl}/cases/${id}/review`, request).pipe(
      tap((recorded) => {
        // Show the API's own answer at once; the reload then brings every list up to date.
        const swap = (list: Case[]) => list.map((c) => (c.id === recorded.id ? recorded : c));
        this._allCases.update(swap);
        this._cases.update(swap);
        this.load();
      }),
    );
  }

  private params(): HttpParams {
    const f = this._filters();
    let params = new HttpParams();
    if (f.state !== 'all') params = params.set('state', f.state);
    if (f.decision) params = params.set('decision', f.decision);
    if (f.domain) params = params.set('domain', f.domain);
    const rule = f.rule?.trim();
    if (rule) params = params.set('rule', rule);
    return params;
  }

  private describe(err: HttpErrorResponse): string {
    return apiErrorText(err, this.baseUrl);
  }
}
