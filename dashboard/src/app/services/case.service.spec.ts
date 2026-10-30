import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { API_BASE_URL } from '../api.config';
import { makeCase } from '../testing/case.fixture';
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

  afterEach(() => http.verify());

  function answer(filtered: unknown[], all: unknown[]): void {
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
    http.expectOne((r) => r.params.keys().length === 0).flush([]);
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

  it('selects a case from the unfiltered list', () => {
    service.load();
    answer([], [makeCase(7, 'Needs Review')]);
    service.select(7);
    expect(service.selected()?.id).toBe(7);
    service.select(99);
    expect(service.selected()).toBeNull();
  });
});
