import { HttpClient, HttpErrorResponse, HttpParams } from '@angular/common/http';
import { Injectable, inject, signal } from '@angular/core';

import { API_BASE_URL } from '../api.config';
import { AuditEvent, AuditEventKind } from '../models/audit.model';
import { apiErrorText } from './api-error';

export interface AuditFilters {
  event: AuditEventKind | null;
  domain: string | null;
  reviewer_id: string | null;
}

export const NO_AUDIT_FILTERS: AuditFilters = { event: null, domain: null, reviewer_id: null };

/** The append-only audit trail, read from the oversight API; the page only shows it. */
@Injectable({ providedIn: 'root' })
export class AuditTrailService {
  private readonly http = inject(HttpClient);
  private readonly baseUrl = inject(API_BASE_URL);

  private readonly _filters = signal<AuditFilters>(NO_AUDIT_FILTERS);
  private readonly _events = signal<AuditEvent[]>([]);
  private readonly _loading = signal(false);
  private readonly _error = signal<string | null>(null);

  readonly filters = this._filters.asReadonly();
  readonly events = this._events.asReadonly();
  readonly loading = this._loading.asReadonly();
  readonly error = this._error.asReadonly();

  setFilters(change: Partial<AuditFilters>): void {
    this._filters.update((f) => ({ ...f, ...change }));
    this.load();
  }

  load(): void {
    this._loading.set(true);
    this._error.set(null);
    this.http.get<AuditEvent[]>(`${this.baseUrl}/audit-events`, { params: this.params() }).subscribe({
      next: (events) => {
        this._events.set(events);
        this._loading.set(false);
      },
      error: (err: HttpErrorResponse) => {
        this._events.set([]);
        this._error.set(apiErrorText(err, this.baseUrl));
        this._loading.set(false);
      },
    });
  }

  /** The download link for the trail as it is filtered now. */
  exportUrl(format: 'json' | 'csv'): string {
    const params = this.params().set('format', format);
    return `${this.baseUrl}/audit-events/export?${params.toString()}`;
  }

  private params(): HttpParams {
    const f = this._filters();
    let params = new HttpParams();
    if (f.event) params = params.set('event', f.event);
    if (f.domain) params = params.set('domain', f.domain);
    if (f.reviewer_id) params = params.set('reviewer_id', f.reviewer_id);
    return params;
  }
}
