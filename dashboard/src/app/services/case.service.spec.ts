import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { API_BASE_URL } from '../api.config';
import { makeCase } from '../testing/case.fixture';
import { makeStats } from '../testing/stats.fixture';
import { CaseService } from './case.service';

const BASE = 'http://api.test';

describe('CaseService', () => {
  let service: CaseService;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: API_BASE_URL, useValue: BASE },
      ],
    });
    service = TestBed.inject(CaseService);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    http.match((r) => r.url === `${BASE}/stats`).forEach((r) => r.flush(makeStats()));
    http.verify();
  });

  function answer(filtered: unknown[], all: unknown[]): void {
    http.match((r) => r.url === `${BASE}/stats`).forEach((r) => r.flush(makeStats()));
    const requests = http.match((r) => r.url === `${BASE}/cases`);
    expect(requests.length).toBe(2);
    requests.find((r) => r.request.params.keys().length > 0)?.flush(filtered);
    requests.find((r) => r.request.params.keys().length === 0)?.flush(all);
  }

  it('asks for pending cases by default and keeps the unfiltered list beside them', () => {
    service.load();
    const filtered = http.expectOne((r) => r.params.get('state') === 'pending');
    const all = http.expectOne((r) => r.url === `${BASE}/cases` && r.params.keys().length === 0);
    expect(service.loading()).toBeTrue();
    filtered.flush([makeCase(2, 'Blocked')]);
    all.flush([makeCase(2, 'Blocked'), makeCase(1, 'Safe')]);
    expect(service.cases().map((c) => c.id)).toEqual([2]);
    expect(service.allCases().map((c) => c.id)).toEqual([2, 1]);
    expect(service.loading()).toBeFalse();
    expect(service.error()).toBeNull();
  });

  it('sends every filter to the API as a query parameter', () => {
    service.setFilters({ decision: 'Needs Review', domain: 'healthcare', rule: ' EU-5(f)-0103-R01 ' });
    const request = http.expectOne((r) => r.params.has('decision'));
    expect(request.request.params.get('state')).toBe('pending');
    expect(request.request.params.get('decision')).toBe('Needs Review');
    expect(request.request.params.get('domain')).toBe('healthcare');
    expect(request.request.params.get('rule')).toBe('EU-5(f)-0103-R01');
    request.flush([]);
    http.expectOne((r) => r.url === `${BASE}/cases` && r.params.keys().length === 0).flush([]);
  });

  it('omits the state for "all" and empty filters', () => {
    service.setFilters({ state: 'all', rule: '   ' });
    const requests = http.match(`${BASE}/cases`);
    expect(requests.length).toBe(2);
    requests.forEach((r) => {
      expect(r.request.params.keys()).toEqual([]);
      r.flush([]);
    });
  });

  it('says when the agent cannot be reached, and shows no cases', () => {
    service.load();
    // forkJoin cancels the second request once the first fails.
    http
      .match((r) => r.url === `${BASE}/cases`)
      .forEach((r) => r.cancelled || r.error(new ProgressEvent('error'), { status: 0 }));
    expect(service.error()).toContain(`Cannot reach the agent at ${BASE}`);
    expect(service.cases()).toEqual([]);
    expect(service.loading()).toBeFalse();
  });

  it("reports the API's own error detail", () => {
    service.load();
    const [first] = http.match((r) => r.url === `${BASE}/cases`);
    first.flush({ detail: 'bad filter' }, { status: 422, statusText: 'Unprocessable' });
    expect(service.error()).toBe("The agent's API answered 422: bad filter");
  });

  it('reads an explanation once per case and reuses it', () => {
    const seen: string[] = [];
    service.explanation(3).subscribe((e) => seen.push(e.summary));
    http.expectOne(`${BASE}/cases/3/explanation`).flush({ summary: 'held', citations: [], total_cited: 0 });
    service.explanation(3).subscribe((e) => seen.push(e.summary));
    http.expectNone(`${BASE}/cases/3/explanation`);
    expect(seen).toEqual(['held', 'held']);
  });

  it('asks again for an explanation whose first request failed', () => {
    service.explanation(3).subscribe({ error: () => undefined });
    http.expectOne(`${BASE}/cases/3/explanation`).flush({ detail: 'x' }, { status: 500, statusText: 'Error' });
    service.explanation(3).subscribe();
    http.expectOne(`${BASE}/cases/3/explanation`).flush({ summary: 's', citations: [], total_cited: 0 });
  });

  it('posts a review as given and reloads the lists after it is recorded', () => {
    let recorded: number | undefined;
    service.review(5, { reviewer_id: 'rev-scholar', verdict: 'approve', notes: '' }).subscribe((c) => (recorded = c.id));
    const post = http.expectOne(`${BASE}/cases/5/review`);
    expect(post.request.method).toBe('POST');
    expect(post.request.body).toEqual({ reviewer_id: 'rev-scholar', verdict: 'approve', notes: '' });
    http.expectNone((r) => r.url === `${BASE}/cases`);
    post.flush(makeCase(5, 'Needs Review', { state: 'reviewed', allowed_verdicts: [] }));
    expect(recorded).toBe(5);
    answer([], []);
  });

  it('shows the recorded case at once, before the reload answers', () => {
    service.load();
    answer([makeCase(5, 'Needs Review')], [makeCase(5, 'Needs Review'), makeCase(4, 'Safe')]);
    service.select(5);
    service.review(5, { reviewer_id: 'rev-scholar', verdict: 'reject', notes: 'n' }).subscribe();
    http.expectOne(`${BASE}/cases/5/review`).flush(makeCase(5, 'Needs Review', { state: 'reviewed', allowed_verdicts: [] }));
    expect(service.selected()?.state).toBe('reviewed');
    expect(service.cases()[0].state).toBe('reviewed');
    expect(service.allCases().map((c) => c.id)).toEqual([5, 4]);
    answer([], []);
  });

  it('does not reload when the API refuses a review', () => {
    let failed = false;
    service.review(5, { reviewer_id: 'rev-scholar', verdict: 'override', notes: '' }).subscribe({
      error: () => (failed = true),
    });
    http.expectOne(`${BASE}/cases/5/review`).flush({ detail: 'no' }, { status: 403, statusText: 'Forbidden' });
    expect(failed).toBeTrue();
    http.expectNone((r) => r.url === `${BASE}/cases`);
  });

  it('reads the figures with every load, beside the case lists', () => {
    service.load();
    http.expectOne(`${BASE}/stats`).flush(makeStats());
    expect(service.stats()?.oversight_compliance.numerator).toBe(3);
    expect(service.statsError()).toBeNull();
    answer([], []);
    service.load();
    http.expectOne(`${BASE}/stats`).flush({ detail: 'x' }, { status: 503, statusText: 'Unavailable' });
    expect(service.stats()).toBeNull();
    expect(service.statsError()).toBe("The agent's API answered 503: x");
    answer([makeCase(1, 'Safe')], [makeCase(1, 'Safe')]);
    expect(service.cases().length).toBe(1);
    expect(service.error()).toBeNull();
  });

  it('reloads on its own only when idle, and remembers when the lists arrived', () => {
    expect(service.lastUpdated()).toBeNull();
    expect(service.refreshIfIdle()).toBeTrue();
    expect(service.refreshIfIdle()).toBeFalse();
    answer([], []);
    expect(service.lastUpdated()).toEqual(jasmine.any(Date));
    service.setEditing(true);
    expect(service.refreshIfIdle()).toBeFalse();
    http.expectNone((r) => r.url === `${BASE}/cases`);
    service.setEditing(false);
    expect(service.refreshIfIdle()).toBeTrue();
    answer([], []);
  });

  it('selects a case from the unfiltered list', () => {
    service.load();
    answer([], [makeCase(7, 'Needs Review')]);
    service.select(7);
    expect(service.selected()?.id).toBe(7);
    service.select(99);
    expect(service.selected()).toBeNull();
  });
});
