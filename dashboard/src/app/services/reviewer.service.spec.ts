import { HttpErrorResponse, provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { API_BASE_URL } from '../api.config';
import { apiErrorText, reviewRefusalText } from './api-error';
import { ReviewerService } from './reviewer.service';

const BASE = 'http://api.test';
const REVIEWERS = [
  { id: 'rev-supervisor', name: 'Supervisor', role: 'supervisor' },
  { id: 'rev-scholar', name: 'Scholar', role: 'domain_reviewer' },
];

describe('ReviewerService', () => {
  let service: ReviewerService;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting(), { provide: API_BASE_URL, useValue: BASE }],
    });
    service = TestBed.inject(ReviewerService);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify());

  it('reads the reviewers once and keeps the chosen one in memory', () => {
    service.load();
    service.load();
    http.expectOne(`${BASE}/reviewers`).flush(REVIEWERS);
    expect(service.reviewers().map((r) => r.id)).toEqual(['rev-supervisor', 'rev-scholar']);
    expect(service.current()).toBeNull();
    service.choose('rev-scholar');
    expect(service.current()?.role).toBe('domain_reviewer');
    service.choose('');
    expect(service.currentId()).toBeNull();
  });

  it('reports a failure and tries again on the next load', () => {
    service.load();
    http.expectOne(`${BASE}/reviewers`).error(new ProgressEvent('error'), { status: 0 });
    expect(service.error()).toContain('Cannot reach the agent');
    service.load();
    http.expectOne(`${BASE}/reviewers`).flush(REVIEWERS);
    expect(service.error()).toBeNull();
  });
});

describe('apiErrorText', () => {
  const err = (status: number, error: unknown) => new HttpErrorResponse({ status, error });

  it("gives the service's own detail", () => {
    expect(apiErrorText(err(403, { detail: 'not permitted' }), BASE)).toBe("The agent's API answered 403: not permitted");
  });

  it("joins request validation's list of messages", () => {
    const detail = [{ loc: ['body', 'verdict'], msg: "Input should be 'approve', 'reject' or 'override'" }, { x: 1 }];
    expect(apiErrorText(err(422, { detail }), BASE)).toBe(
      'The agent\'s API answered 422: Input should be \'approve\', \'reject\' or \'override\'; {"x":1}',
    );
  });

  it('words a refused review by its kind, keeping the reason', () => {
    expect(reviewRefusalText(err(403, { detail: 'Only a supervisor may.' }), BASE)).toBe('Not permitted: Only a supervisor may.');
    expect(reviewRefusalText(err(409, { detail: 'case 4 has already been reviewed' }), BASE)).toBe(
      'Not possible: case 4 has already been reviewed.',
    );
    expect(reviewRefusalText(err(422, {}), BASE)).toBe('Missing or invalid.');
    expect(reviewRefusalText(err(500, { detail: 'boom' }), BASE)).toBe("The agent's API answered 500: boom");
    expect(reviewRefusalText(err(0, null), BASE)).toContain('Cannot reach the agent');
  });

  it('gives the status alone when there is no detail', () => {
    expect(apiErrorText(err(500, 'boom'), BASE)).toBe("The agent's API answered 500");
  });
});
