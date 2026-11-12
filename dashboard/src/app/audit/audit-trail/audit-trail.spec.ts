import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';

import { API_BASE_URL } from '../../api.config';
import { AuditEvent } from '../../models/audit.model';
import { AuditTrailService } from '../../services/audit-trail.service';
import { AuditTrailComponent, agreementText, eventText } from './audit-trail.component';

const BASE = 'http://api.test';
const REVIEWERS = [
  { id: 'rev-supervisor', name: 'Supervisor', role: 'supervisor' },
  { id: 'rev-scholar', name: 'Scholar', role: 'domain_reviewer' },
];

function event(id: number, overrides: Partial<AuditEvent> = {}): AuditEvent {
  return {
    event_id: id,
    timestamp_utc: '2026-10-30T14:46:40+00:00',
    event: 'case_created',
    case_id: 4,
    domain: 'education',
    intent: 'proctoring_flag',
    actor: 'deployer',
    target: 'student',
    description: null,
    agent_status_label: 'Blocked',
    coverage: 'covered',
    submitted_autonomy_level: null,
    submitted_human_in_the_loop: null,
    read_autonomy_level: 'unspecified',
    read_human_in_the_loop: false,
    context_contradiction: false,
    case_review_reason: null,
    review_reason: null,
    hold_reason: null,
    declared_control: null,
    exception: null,
    cited_rules_count: 1,
    cited_rule_ids: ['EU-5(f)-0103-R01'],
    deciding_rule_id: 'EU-5(f)-0103-R01',
    deciding_anchor: 'EU-Art5(1)(f)',
    deciding_framework: 'EU_AI_ACT',
    reviewer_id: null,
    reviewer_role: null,
    verdict: null,
    agrees_with_agent: null,
    override_policy: null,
    override_policy_version: null,
    notes: null,
    refusal_status: null,
    refusal_reason: null,
    corpus_freeze: '1.0',
    ...overrides,
  };
}

function trail(): AuditEvent[] {
  return [
    event(3, {
      event: 'review_recorded',
      reviewer_id: 'rev-supervisor',
      reviewer_role: 'supervisor',
      verdict: 'override',
      agrees_with_agent: false,
      override_policy: 'OVERRIDE-POLICY:emotion-recognition-medical',
      override_policy_version: '1.0.0',
      notes: 'Medical exception invoked.',
    }),
    event(2, { case_id: 2, domain: 'healthcare', intent: 'clinical_documentation', agent_status_label: 'Safe', deciding_anchor: null, deciding_framework: null, deciding_rule_id: null }),
    event(1),
  ];
}

describe('the audit trail page', () => {
  let http: HttpTestingController;
  let page: ComponentFixture<AuditTrailComponent>;

  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [AuditTrailComponent],
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        provideRouter([]),
        { provide: API_BASE_URL, useValue: BASE },
      ],
    });
    http = TestBed.inject(HttpTestingController);
    page = TestBed.createComponent(AuditTrailComponent);
    page.detectChanges();
    http.expectOne(`${BASE}/reviewers`).flush(REVIEWERS);
  });

  afterEach(() => http.verify());

  function text(selector: string): string[] {
    return Array.from(page.nativeElement.querySelectorAll(selector) as NodeListOf<HTMLElement>).map(
      (n) => n.textContent?.replace(/\s+/g, ' ').trim() ?? '',
    );
  }

  function answer(events: AuditEvent[], match: (params: URLSearchParams) => boolean = () => true): void {
    const request = http.expectOne((r) => r.url === `${BASE}/audit-events` && match(new URLSearchParams(r.params.toString())));
    request.flush(events);
    page.detectChanges();
  }

  function choose(selector: string, value: string): void {
    const select = page.nativeElement.querySelector(selector) as HTMLSelectElement;
    select.value = value;
    select.dispatchEvent(new Event('change'));
  }

  it('loads the whole trail when it opens and shows each event as recorded', () => {
    answer(trail(), (p) => p.toString() === '');
    expect(text('.count')).toEqual(['3 events']);
    expect(text('.event')).toEqual(['Review recorded', 'Agent decided', 'Agent decided']);
    // Local time, with its offset shown, so it can be matched with the export's UTC times.
    expect(text('.time').every((t) => /^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2} GMT/.test(t))).toBeTrue();
    expect(text('th')[0]).toBe('Time (your local time)');
    expect(text('.case a')).toEqual(['C-4', 'C-2', 'C-4']);
    expect(text('td .chip')).toEqual(['Blocked', 'Safe', 'Blocked']);
    expect(text('.provision .anchor')).toEqual(['EU-Art5(1)(f)', 'EU-Art5(1)(f)']);
    expect(text('.provision .framework')).toEqual(['EU_AI_ACT', 'EU_AI_ACT']);
    expect(text('.provision .none')).toEqual(['none cited']);
    expect(text('.reviewer')).toEqual(['Supervisor (supervisor)', '', '']);
    expect(text('.verdict')).toEqual(['Override', '', '']);
    expect(text('.agreement')).toEqual(['Departs', '', '']);
    expect(text('.policy')).toEqual(['OVERRIDE-POLICY:emotion-recognition-medical', '', '']);
    expect(text('.notes')).toEqual(['Medical exception invoked.', '', '']);
    expect(page.nativeElement.querySelector('.agreement--departs')).toBeTruthy();
    expect(page.nativeElement.textContent).not.toContain('Sample data');
  });

  it('links each case to its panel on the review queue', () => {
    answer(trail());
    const link = page.nativeElement.querySelector('.case a') as HTMLAnchorElement;
    expect(link.getAttribute('href')).toBe('/queue?case=4');
  });

  it('sends the event, domain and reviewer filters to the API, and the exports follow them', () => {
    answer(trail());
    choose('.filter-event', 'review_recorded');
    answer([trail()[0]], (p) => p.get('event') === 'review_recorded');
    choose('.filter-domain', 'education');
    answer([trail()[0]], (p) => p.get('event') === 'review_recorded' && p.get('domain') === 'education');
    choose('.filter-reviewer', 'rev-supervisor');
    answer([trail()[0]], (p) => p.get('reviewer_id') === 'rev-supervisor');
    expect(TestBed.inject(AuditTrailService).filters()).toEqual({
      event: 'review_recorded',
      domain: 'education',
      reviewer_id: 'rev-supervisor',
    });
    const json = page.nativeElement.querySelector('.export--json') as HTMLAnchorElement;
    const csv = page.nativeElement.querySelector('.export--csv') as HTMLAnchorElement;
    expect(json.getAttribute('href')).toBe(
      `${BASE}/audit-events/export?event=review_recorded&domain=education&reviewer_id=rev-supervisor&format=json`,
    );
    expect(csv.getAttribute('href')).toBe(
      `${BASE}/audit-events/export?event=review_recorded&domain=education&reviewer_id=rev-supervisor&format=csv`,
    );
    expect(json.hasAttribute('download')).toBeTrue();
    choose('.filter-event', '');
    answer(trail(), (p) => !p.has('event'));
  });

  it('exports the whole trail when nothing is filtered', () => {
    answer(trail());
    expect((page.nativeElement.querySelector('.export--csv') as HTMLAnchorElement).getAttribute('href')).toBe(
      `${BASE}/audit-events/export?format=csv`,
    );
  });

  it('offers the covered domains and any other domain the trail holds', () => {
    answer([event(1, { domain: 'finance' })]);
    expect(text('.filter-domain option')).toEqual(['All domains', 'education', 'finance', 'healthcare']);
  });

  it('says when the trail is loading, empty, or cannot be read', () => {
    expect(text('.message')).toEqual(['Loading the audit trail…']);
    answer([]);
    expect(text('.message--empty')).toEqual(['No events match these filters.']);
    expect(text('.count')).toEqual(['0 events']);
    TestBed.inject(AuditTrailService).load();
    http.expectOne(`${BASE}/audit-events`).error(new ProgressEvent('error'), { status: 0 });
    page.detectChanges();
    expect(text('.message--error')[0]).toContain('Cannot reach the agent');
  });

  it('shows a refused attempt with its status, reason and attempted notes', () => {
    answer([
      event(5, {
        event: 'review_refused',
        reviewer_id: 'rev-scholar',
        reviewer_role: 'domain_reviewer',
        verdict: 'override',
        notes: 'Seizure study.',
        refusal_status: 403,
        refusal_reason: "The override policy does not let the role 'domain_reviewer' override this block.",
      }),
    ]);
    expect(text('.event')).toEqual(['Review refused']);
    expect(page.nativeElement.querySelector('.event-row--review_refused')).toBeTruthy();
    expect(text('.refusal')).toEqual(["403: The override policy does not let the role 'domain_reviewer' override this block."]);
    expect(text('.notes')).toEqual(['Seizure study.']);
    expect(text('.verdict')).toEqual(['Override']);
    expect(text('.agreement')).toEqual(['']);
  });

  it('offers refused attempts in the event filter', () => {
    answer(trail());
    expect(text('.filter-event option')).toEqual(['All events', 'Agent decided', 'Review recorded', 'Review refused']);
    const select = page.nativeElement.querySelector('.filter-event') as HTMLSelectElement;
    select.value = 'review_refused';
    select.dispatchEvent(new Event('change'));
    answer([], (p) => p.get('event') === 'review_refused');
  });

  it('explains every column in plain words, without pointing at a file', () => {
    answer(trail());
    const shown = text('th').map((t) => t.replace(' (your local time)', ''));
    const explained = text('.column-help dt');
    expect(explained).toEqual(shown);
    expect(page.nativeElement.textContent).not.toContain('docs/');
    expect(page.nativeElement.querySelector('.column-help')?.hasAttribute('open')).toBeFalse();
  });

  it('puts events and agreement into words', () => {
    answer([]);
    expect(eventText('case_created')).toBe('Agent decided');
    expect(eventText('review_recorded')).toBe('Review recorded');
    expect(eventText('review_refused')).toBe('Review refused');
    expect(agreementText(event(1))).toBe('');
    expect(agreementText(event(2, { agrees_with_agent: true }))).toBe('Agrees');
    expect(agreementText(event(3, { agrees_with_agent: false }))).toBe('Departs');
  });
});
