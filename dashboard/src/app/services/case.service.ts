import { HttpClient, HttpErrorResponse, HttpParams } from '@angular/common/http';
import { Injectable, computed, inject, signal } from '@angular/core';
import { forkJoin } from 'rxjs';

import { API_BASE_URL } from '../api.config';
import { Case, CaseState, DecisionLabel } from '../models/case.model';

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

  readonly filters = this._filters.asReadonly();
  /** The cases matching the filters (the queue). */
  readonly cases = this._cases.asReadonly();
  /** Every case, unfiltered (the KPI strip and the alert banner). */
  readonly allCases = this._allCases.asReadonly();
  readonly loading = this._loading.asReadonly();
  readonly error = this._error.asReadonly();
  readonly selectedId = this._selectedId.asReadonly();
  readonly selected = computed(
    () => this._allCases().find((c) => c.id === this._selectedId()) ?? null,
  );

  setFilters(change: Partial<CaseFilters>): void {
    this._filters.update((f) => ({ ...f, ...change }));
    this.load();
  }

  select(id: number | null): void {
    this._selectedId.set(id);
  }

  load(): void {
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
      },
      error: (err: HttpErrorResponse) => {
        this._cases.set([]);
        this._allCases.set([]);
        this._error.set(this.describe(err));
        this._loading.set(false);
      },
    });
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
    if (err.status === 0) {
      return `Cannot reach the agent at ${this.baseUrl}. Is the API running (python -m governance_api)?`;
    }
    const detail = typeof err.error?.detail === 'string' ? `: ${err.error.detail}` : '';
    return `The agent's API answered ${err.status}${detail}`;
  }
}
