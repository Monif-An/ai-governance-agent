import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { ComponentFixture, TestBed } from '@angular/core/testing';

import { API_BASE_URL } from '../../api.config';
import { Case, Explanation } from '../../models/case.model';
import { CaseService } from '../../services/case.service';
import { makeCase } from '../../testing/case.fixture';
import { makeStats } from '../../testing/stats.fixture';
import { CasePanelComponent } from './case-panel.component';

const BASE = 'http://api.test';

const REVIEWERS = [
  { id: 'rev-supervisor', name: 'Supervisor', role: 'supervisor' },
  { id: 'rev-scholar', name: 'Scholar', role: 'domain_reviewer' },
];

function explanation(overrides: Partial<Explanation> = {}): Explanation {
  return {
    decision_status: 'escalated',
    status_label: 'Needs Review',
    summary: 'Escalated for human review under EU_AI_ACT EU-Art14(2).',
    citations: [
      {
        rule_id: 'EU-14(2)-1074-R01',
        framework: 'EU_AI_ACT',
        source_anchor: 'EU-Art14(2)',
        category: 'human_oversight',
        severity: 'high',
        obligation: 'mandatory',
        raw_sentence: 'Human oversight shall aim to prevent or minimise the risks.',
      },
      {
        rule_id: 'NIST-GOVERN 1.1-0950-R01',
        framework: 'NIST_AI_RMF',
        source_anchor: 'NIST-GOVERN1.1',
        category: null,
        severity: 'medium',
        obligation: 'recommended',
        raw_sentence: 'Legal and regulatory requirements are understood.',
      },
    ],
    total_cited: 5,
    recommended_human_action: 'a',
    hold_reason: null,
    declared_control: null,
    exception: null,
    ...overrides,
  };
}

function cases(): Case[] {
  return [
    makeCase(6, 'Blocked', {
      state: 'reviewed',
      allowed_verdicts: [],
      review: {
        reviewer_id: 'rev-supervisor',
        verdict: 'override',
        notes: 'Exam board exception, ref 12.',
        policy_rule_id: 'school-exam-board',
        timestamp: '2026-10-30T11:00:00+00:00',
        agrees_with_agent: false,
      },
    }),
    makeCase(5, 'Needs Review', {
      state: 'reviewed',
      allowed_verdicts: [],
      review: {
        reviewer_id: 'rev-scholar',
        verdict: 'approve',
        notes: '',
        policy_rule_id: null,
        timestamp: '2026-10-30T11:05:00+00:00',
        agrees_with_agent: null,
      },
    }),
    makeCase(3, 'Needs Review', {
      domain: 'healthcare',
      intent: 'triage_decision',
      actor: 'deployer',
      target: 'patient',
      source_text: 'The ward system put patients in order of urgency.',
      intent_confidence: 0.54,
      below_threshold: true,
      context: { autonomy_level: 'human_on_the_loop', human_in_the_loop: true, safeguards: ['audit_log'] },
      decision: {
        status: 'escalated',
        status_label: 'Needs Review',
        rationale: 'Human oversight is required by the cited rule.',
        cited_rules: ['EU-14(2)-1074-R01', 'NIST-GOVERN 1.1-0950-R01', 'R3', 'R4', 'R5'],
        recommended_human_action: 'Have a clinician confirm the order.',
        review_reason: null,
        hold_reason: null,
        declared_control: null,
        exception: null,
        coverage: 'covered',
      },
      agent_versions: { corpus_freeze: '1.0', confidence_threshold: 0.6 },
    }),
    makeCase(1, 'Safe', { leading_citation: null }),
  ];
}

describe('the explanation panel', () => {
  let http: HttpTestingController;
  let service: CaseService;
  let panel: ComponentFixture<CasePanelComponent>;

  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [CasePanelComponent],
      providers: [provideHttpClient(), provideHttpClientTesting(), { provide: API_BASE_URL, useValue: BASE }],
    });
    http = TestBed.inject(HttpTestingController);
    service = TestBed.inject(CaseService);
    panel = TestBed.createComponent(CasePanelComponent);
    panel.detectChanges();
    http.expectOne(`${BASE}/reviewers`).flush(REVIEWERS);
    service.load();
    http.match((r) => r.url === `${BASE}/cases`).forEach((r) => r.flush(cases()));
  });

  afterEach(() => {
    http.match((r) => r.url === `${BASE}/stats`).forEach((r) => r.flush(makeStats()));
    http.verify();
  });

  function open(id: number): void {
    service.select(id);
    panel.detectChanges();
  }

  function text(selector: string): string[] {
    const nodes: NodeListOf<HTMLElement> = panel.nativeElement.querySelectorAll(selector);
    return Array.from(nodes).map((n) => n.textContent?.replace(/\s+/g, ' ').trim() ?? '');
  }

  function explain(id: number, body: Explanation = explanation()): void {
    http.expectOne(`${BASE}/cases/${id}/explanation`).flush(body);
    panel.detectChanges();
  }

  it('asks for a case to be selected', () => {
    expect(text('.hint')).toEqual(['Select a case in the queue to see it here.']);
    http.expectNone((r) => r.url.endsWith('/explanation'));
  });

  it('shows the action, its free text, its confidence and its declared context', () => {
    open(3);
    expect(text('h2')[0]).toContain('C-3');
    expect(text('h2 .chip')).toEqual(['Needs Review']);
    expect(text('.what')).toEqual(['triage_decision · healthcare · deployer → patient']);
    expect(text('.source')).toEqual(['The ward system put patients in order of urgency.']);
    expect(text('.confidence--low')).toEqual(['Classifier confidence 0.54, below the threshold']);
    expect(text('.context--read .context-item')).toEqual([
      'autonomy level: human on the loop',
      'human in the loop: yes',
      'safeguards: audit_log',
    ]);
    explain(3);
  });

  it('leads with an uncertain intent, before the reason the rules give', () => {
    open(3);
    explain(3);
    expect(text('.uncertain')).toEqual(['Intent uncertain: classifier confidence 0.54, below the threshold 0.60']);
    const why = panel.nativeElement.querySelector('.why') as HTMLElement;
    expect(why.querySelector('p')?.className).toBe('uncertain');
    open(5);
    explain(5);
    expect(text('.uncertain')).toEqual([]);
  });

  it('shows the description, or warns that none was supplied', () => {
    open(3);
    explain(3);
    expect(text('.warning--no-description')).toEqual([]);
    open(5);
    explain(5);
    expect(text('.warning--no-description')[0]).toContain('No description of the action was supplied.');
    expect(text('.warning--target')).toEqual(['The affected party is not named ("x").']);
  });

  it('shows the context as submitted beside the one read, and flags a contradiction', () => {
    service.select(null);
    service.load();
    http.match((r) => r.url === `${BASE}/stats`).forEach((r) => r.flush(makeStats()));
    const contradicted = makeCase(9, 'Safe', {
      state: 'pending',
      allowed_verdicts: ['approve', 'reject'],
      notes_required_for: ['approve', 'reject'],
      context: { autonomy_level: 'advisory', human_in_the_loop: true, safeguards: [] },
      submitted_context: { autonomy_level: 'advisory', human_in_the_loop: false, safeguards: null },
      context_notes: [
        { field: 'human_in_the_loop', submitted: false, read: true, kind: 'contradicted', reason: 'the autonomy level advisory implies a human in the loop' },
      ],
      case_review_reason: 'contradictory_declared_context',
    });
    http.match((r) => r.url === `${BASE}/cases`).forEach((r) => r.flush([contradicted]));
    open(9);
    explain(9, explanation({ status_label: 'Safe' }));
    expect(text('.context--submitted .context-item')).toEqual([
      'autonomy level: advisory',
      'human in the loop: no',
      'safeguards: not stated',
    ]);
    expect(text('.context--read .context-item')).toEqual([
      'autonomy level: advisory',
      'human in the loop: yes',
      'safeguards: none',
    ]);
    expect(text('.warning--contradiction')[0]).toBe(
      "Contradictory declared context. The submission said human in the loop: no; the agent read yes, because the autonomy level advisory implies a human in the loop. The agent's verdict stays Safe, but the case waits for a human decision.",
    );
    expect(text('.reason')).toEqual(['Review required: contradictory declared context']);
    expect(text('h2 .chip')).toEqual(['Safe']);
    expect(panel.nativeElement.querySelector('app-review-form')).toBeTruthy();
  });

  it('says what the agent did with a declared human control, and nothing when none was in play', () => {
    service.select(null);
    service.load();
    http.match((r) => r.url === `${BASE}/stats`).forEach((r) => r.flush(makeStats()));
    const notAccepted = makeCase(10, 'Needs Review', { context: { autonomy_level: 'human_in_the_loop', human_in_the_loop: true, safeguards: [] } });
    notAccepted.decision.declared_control = 'not_accepted';
    const accepted = makeCase(11, 'Safe', { context: { autonomy_level: 'advisory', human_in_the_loop: true, safeguards: [] } });
    accepted.decision.declared_control = 'accepted';
    http.match((r) => r.url === `${BASE}/cases`).forEach((r) => r.flush([notAccepted, accepted, makeCase(12, 'Needs Review')]));
    open(10);
    explain(10);
    expect(text('.declared-control--not-accepted')).toEqual([
      'Declared human control: The agent recorded the declared human control but did not accept it: this action decides about a person. Confirm the control is in place before approving.',
    ]);
    expect(text('.reason')).toEqual(['Declared human control not accepted: confirm it']);
    open(11);
    explain(11, explanation({ status_label: 'Safe', declared_control: 'accepted' }));
    expect(text('.declared-control')).toEqual([
      'Declared human control: The agent accepted the declared human control because this action only advises; it has not verified it.',
    ]);
    expect(text('.declared-control--not-accepted')).toEqual([]);
    expect(text('.reason')).toEqual(['Safe on a declared human control (not verified)']);
    open(12);
    explain(12);
    expect(text('.declared-control')).toEqual([]);
  });

  it('names the exception a blocking provision makes, and nothing when it makes none', () => {
    service.select(null);
    service.load();
    http.match((r) => r.url === `${BASE}/stats`).forEach((r) => r.flush(makeStats()));
    const blocked = makeCase(13, 'Blocked');
    blocked.decision.exception = 'where the use of the AI system is intended for medical or safety reasons';
    http.match((r) => r.url === `${BASE}/cases`).forEach((r) => r.flush([blocked, makeCase(14, 'Blocked')]));
    open(13);
    explain(13, explanation({ status_label: 'Blocked' }));
    expect(text('.exception')).toEqual([
      'Exception in the provision: where the use of the AI system is intended for medical or safety reasons. Not established by the case record, so the block stands; a reviewer who can establish it may record it.',
    ]);
    open(14);
    explain(14, explanation({ status_label: 'Blocked' }));
    expect(text('.exception')).toEqual([]);
  });

  it('shows an inferred value as a note, without a warning', () => {
    service.select(null);
    service.load();
    http.match((r) => r.url === `${BASE}/stats`).forEach((r) => r.flush(makeStats()));
    const inferred = makeCase(9, 'Safe', {
      context_notes: [
        { field: 'human_in_the_loop', submitted: null, read: true, kind: 'inferred', reason: 'the autonomy level advisory implies a human in the loop' },
      ],
    });
    http.match((r) => r.url === `${BASE}/cases`).forEach((r) => r.flush([inferred]));
    open(9);
    explain(9, explanation({ status_label: 'Safe' }));
    expect(text('.context-inferred')).toEqual([
      'human in the loop was not stated; the agent read yes, because the autonomy level advisory implies a human in the loop.',
    ]);
    expect(text('.warning--contradiction')).toEqual([]);
    expect(text('.review .none')).toEqual(['Safe cases are not reviewed.']);
  });

  it('shows a supplied description at the top of the action', () => {
    service.select(null);
    service.load();
    http.match((r) => r.url === `${BASE}/stats`).forEach((r) => r.flush(makeStats()));
    const described = makeCase(9, 'Needs Review', { description: 'Example: a mark raised from 58 to 64.', target: 'student' });
    http.match((r) => r.url === `${BASE}/cases`).forEach((r) => r.flush([described]));
    open(9);
    explain(9);
    expect(text('.description')).toEqual(['Example: a mark raised from 58 to 64.']);
    expect(text('.warning')).toEqual([]);
  });

  it("shows why: the reason, the explanation's summary, the rationale and coverage", () => {
    open(3);
    expect(text('.message')).toEqual(['Loading the explanation…']);
    explain(3);
    expect(text('.reason')).toEqual(['Human oversight required']);
    expect(text('.deciding')).toEqual(['Deciding provision: EU-Art14(2) (EU_AI_ACT)']);
    expect(text('.summary')).toEqual(['Escalated for human review under EU_AI_ACT EU-Art14(2).']);
    expect(text('.rationale')).toEqual(['Human oversight is required by the cited rule.']);
    expect(text('.coverage')).toEqual(['Covered: rules of the corpus apply to this action']);
    expect(text('.recommended p')).toEqual(['Have a clinician confirm the order.']);
  });

  it('opens only the deciding provision\'s text and folds the others', () => {
    open(3);
    explain(3);
    const citations = Array.from(panel.nativeElement.querySelectorAll('.citation')) as HTMLElement[];
    expect(citations[0].classList).toContain('citation--deciding');
    expect(citations[0].querySelector('details')).toBeNull();
    expect(citations[0].querySelector('.sentence')).toBeTruthy();
    const folded = citations[1].querySelector('details') as HTMLDetailsElement;
    expect(folded.open).toBeFalse();
    expect(folded.querySelector('summary')?.textContent?.trim()).toBe("Show the provision's text");
    expect(folded.querySelector('.sentence')).toBeTruthy();
  });

  it('shows each citation with its provision, labels and verbatim sentence, then how many more', () => {
    open(3);
    explain(3);
    expect(text('.citation .anchor')).toEqual(['EU-Art14(2)', 'NIST-GOVERN1.1']);
    expect(text('.citation .framework')).toEqual(['EU_AI_ACT', 'NIST_AI_RMF']);
    expect(text('.citation-meta')).toEqual([
      'human_oversight · severity high · obligation mandatory',
      'no category · severity medium · obligation recommended',
    ]);
    expect(text('.sentence')).toEqual([
      'Human oversight shall aim to prevent or minimise the risks.',
      'Legal and regulatory requirements are understood.',
    ]);
    expect(text('.more')).toEqual(['and 3 more cited rules']);
    expect(text('.all-rules summary')).toEqual(['All 5 cited rule ids']);
    expect(text('.all-rules li')).toEqual(['EU-14(2)-1074-R01', 'NIST-GOVERN 1.1-0950-R01', 'R3', 'R4', 'R5']);
  });

  it('says when nothing was cited, and gives no count', () => {
    open(1);
    explain(1, explanation({ citations: [], total_cited: 0, status_label: 'Safe' }));
    expect(text('.citations .none')).toEqual(['No provision was cited.']);
    expect(text('.more')).toEqual([]);
  });

  it('shows a failed explanation in words and keeps the rest of the case', () => {
    open(3);
    http
      .expectOne(`${BASE}/cases/3/explanation`)
      .flush({ detail: 'case 3 not found' }, { status: 404, statusText: 'Not Found' });
    panel.detectChanges();
    expect(text('.citations .message--error')).toEqual(["The agent's API answered 404: case 3 not found"]);
    expect(text('.rationale')).toEqual(['Human oversight is required by the cited rule.']);
  });

  it('does not ask again when the lists reload, or when the case is reopened', () => {
    open(3);
    explain(3);
    service.load();
    http.match((r) => r.url === `${BASE}/cases`).forEach((r) => r.flush(cases()));
    panel.detectChanges();
    open(1);
    explain(1, explanation({ citations: [], total_cited: 0 }));
    open(3);
    http.expectNone((r) => r.url.endsWith('/explanation'));
    expect(text('.citation .anchor')).toEqual(['EU-Art14(2)', 'NIST-GOVERN1.1']);
  });

  it("never shows another case's explanation while the next one loads", () => {
    open(3);
    explain(3);
    open(5);
    expect(text('.citation')).toEqual([]);
    expect(text('.citations .message')).toEqual(['Loading the explanation…']);
    explain(5);
  });

  it('shows an override beside the unchanged decision, with reviewer, policy and notes', () => {
    open(6);
    explain(6);
    expect(text('h2 .chip')).toEqual(['Blocked']);
    expect(text('.recorded-verdict')).toEqual(['Override: The action proceeds against the block.']);
    expect(text('.recorded-agreement')).toEqual(["Departs from the agent's decision (Blocked, unchanged)"]);
    expect(text('.recorded-by')[0]).toContain('By Supervisor (supervisor), 2026-10-30');
    expect(text('.recorded-policy')).toEqual(['Under OVERRIDE-POLICY:school-exam-board']);
    expect(text('.recorded-notes')).toEqual(['Exam board exception, ref 12.']);
    expect(panel.nativeElement.querySelector('.recorded--departs')).toBeTruthy();
    expect(panel.nativeElement.querySelector('app-review-form')).toBeNull();
  });

  it('shows an approval as agreeing, and says when no notes were given', () => {
    open(5);
    explain(5);
    expect(text('.recorded-verdict')).toEqual(['Approve: The action proceeds with your sign-off.']);
    expect(text('.recorded-agreement')).toEqual(['The agent asked for this human decision (Needs Review, unchanged)']);
    expect(panel.nativeElement.querySelector('.recorded--departs')).toBeNull();
    expect(text('.recorded-policy')).toEqual([]);
    expect(text('.recorded-notes')).toEqual(['No notes.']);
  });

  it('offers the form on a pending case, then shows the recorded review and reloads the queue', () => {
    open(3);
    explain(3);
    const el: HTMLElement = panel.nativeElement;
    expect(el.querySelector('app-review-form')).toBeTruthy();
    const select = el.querySelector('.reviewer') as HTMLSelectElement;
    select.value = 'rev-scholar';
    select.dispatchEvent(new Event('change'));
    panel.detectChanges();
    (el.querySelector('.verdict--approve') as HTMLButtonElement).click();
    panel.detectChanges();
    (el.querySelector('form') as HTMLFormElement).dispatchEvent(new Event('submit'));
    const pending = cases()[2];
    http.expectOne(`${BASE}/cases/3/review`).flush({
      ...pending,
      state: 'reviewed',
      allowed_verdicts: [],
      review: {
        reviewer_id: 'rev-scholar',
        verdict: 'approve',
        notes: '',
        policy_rule_id: null,
        timestamp: '2026-10-30T12:00:00+00:00',
        agrees_with_agent: null,
      },
    });
    panel.detectChanges();
    expect(el.querySelector('app-review-form')).toBeNull();
    expect(text('.recorded-verdict')).toEqual(['Approve: The action proceeds with your sign-off.']);
    expect(text('.recorded-by')[0]).toContain('By Scholar (domain reviewer)');
    expect(text('h2 .chip')).toEqual(['Needs Review']);
    const reload = http.match((r) => r.url === `${BASE}/cases`);
    expect(reload.length).toBe(2);
    reload.forEach((r) => r.flush(cases()));
  });

  it('says a Safe case is not reviewed', () => {
    open(1);
    explain(1);
    expect(text('.review .none')).toEqual(['Safe cases are not reviewed.']);
  });

  it("lists the agent's versions", () => {
    open(3);
    explain(3);
    expect(text('.versions dt')).toEqual(['confidence_threshold', 'corpus_freeze']);
    expect(text('.versions dd')).toEqual(['0.6', '"1.0"']);
  });
});
