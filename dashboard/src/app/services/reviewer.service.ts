import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { Injectable, computed, inject, signal } from '@angular/core';

import { API_BASE_URL } from '../api.config';
import { Reviewer } from '../models/case.model';
import { apiErrorText } from './api-error';

/** The reviewers the API knows, and the one chosen in this tab (kept in memory only). */
@Injectable({ providedIn: 'root' })
export class ReviewerService {
  private readonly http = inject(HttpClient);
  private readonly baseUrl = inject(API_BASE_URL);

  private readonly _reviewers = signal<Reviewer[]>([]);
  private readonly _currentId = signal<string | null>(null);
  private readonly _error = signal<string | null>(null);
  private requested = false;

  readonly reviewers = this._reviewers.asReadonly();
  readonly currentId = this._currentId.asReadonly();
  readonly error = this._error.asReadonly();
  readonly current = computed(
    () => this._reviewers().find((r) => r.id === this._currentId()) ?? null,
  );

  /** Read the reviewers once; later calls do nothing unless the first one failed. */
  load(): void {
    if (this.requested) return;
    this.requested = true;
    this.http.get<Reviewer[]>(`${this.baseUrl}/reviewers`).subscribe({
      next: (reviewers) => {
        this._reviewers.set(reviewers);
        this._error.set(null);
      },
      error: (err: HttpErrorResponse) => {
        this.requested = false;
        this._error.set(apiErrorText(err, this.baseUrl));
      },
    });
  }

  choose(id: string | null): void {
    this._currentId.set(id || null);
  }
}
