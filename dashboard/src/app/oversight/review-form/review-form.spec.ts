import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { ComponentFixture, TestBed } from '@angular/core/testing';

import { API_BASE_URL } from '../../api.config';
import { Case } from '../../models/case.model';
import { CaseService } from '../../services/case.service';
import { ReviewerService } from '../../services/reviewer.service';
import { makeCase } from '../../testing/case.fixture';
import { ReviewFormComponent } from './review-form.component';

const BASE = 'http://api.test';
const REVIEWERS = [
  { id: 'rev-supervisor', name: 'Supervisor', role: 'supervisor' },
  { id: 'rev-scholar', name: 'Scholar', role: 'domain_reviewer' },
];

const REFUSED = {
  permitted: false,
  rule_ids: [],
  reason: "No rule of the organisation's override policy permits overriding this block.",
  grounds: [],
};
const PERMITTED = {
  permitted: true,
  rule_ids: ['exam-board'],
  reason: 'Overridable by: supervisor',
  grounds: [
    {
      rule_id: 'exam-board',
      kind: 'legal_exception',
      roles: ['supervisor'],
      exception: 'Art. 5(1)(f): medical or safety reasons',
      reason: 'State the purpose in the notes.',
    },
  ],
};

describe('the review form', () => {
  let http: HttpTestingController;
  let form: ComponentFixture<ReviewFormComponent>;

  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [ReviewFormComponent],
      providers: [provideHttpClient(), provideHttpClientTesting(), { provide: API_BASE_URL, useValue: BASE }],
    });
    http = TestBed.inject(HttpTestingController);
    const reviewers = TestBed.inject(ReviewerService);
    reviewers.load();
    http.expectOne(`${BASE}/reviewers`).flush(REVIEWERS);
    form = TestBed.createComponent(ReviewFormComponent);
  });

  afterEach(() => http.verify());

  function show(c: Case): void {
    form.componentRef.setInput('case', c);
    form.detectChanges();
  }

  function el(): HTMLElement {
    return form.nativeElement;
  }

  function text(selector: string): string[] {
    return Array.from(el().querySelectorAll<HTMLElement>(selector)).map(
      (n) => n.textContent?.replace(/\s+/g, ' ').trim() ?? '',
    );
  }

  function button(selector: string): HTMLButtonElement {
    return el().querySelector(selector) as HTMLButtonElement;
  }

  function chooseReviewer(id: string): void {
    const select = el().querySelector('.reviewer') as HTMLSelectElement;
    select.value = id;
    select.dispatchEvent(new Event('change'));
    form.detectChanges();
  }

  function writeNotes(notes: string): void {
    const area = el().querySelector('.notes') as HTMLTextAreaElement;
    area.value = notes;
    area.dispatchEvent(new Event('input'));
    form.detectChanges();
  }

  function click(selector: string): void {
    button(selector).click();
    form.detectChanges();
  }

  function submit(): void {
    (el().querySelector('form') as HTMLFormElement).dispatchEvent(new Event('submit'));
    form.detectChanges();
  }

  /** Answer the reload a recorded review starts (the queue and the whole store). */
  function answerReload(): void {
    http.match((r) => r.url === `${BASE}/cases` || r.url === `${BASE}/stats`).forEach((r) => r.flush([]));
  }

  it('offers the reviewers the API lists', () => {
    show(makeCase(3, 'Needs Review'));
    expect(text('.reviewer option')).toEqual(['Choose a reviewer', 'Supervisor (supervisor)', 'Scholar (domain reviewer)']);
  });

  it('offers Approve and Stop the action for Needs Review, each with what it does', () => {
    show(makeCase(3, 'Needs Review'));
    expect(text('.verdict')).toEqual(['Approve', 'Stop the action']);
    expect(text('.meaning')).toEqual(['The action proceeds with your sign-off.', 'The action is stopped.']);
    expect(text('.override-reason')).toEqual([]);
  });

  it("offers exactly the API's verdicts, even where they differ from the label's usual pair", () => {
    show(makeCase(3, 'Needs Review', { allowed_verdicts: ['reject'] }));
    expect(text('.verdict')).toEqual(['Stop the action']);
    show(makeCase(4, 'Blocked', { allowed_verdicts: [], override: PERMITTED }));
    expect(text('.verdict')).toEqual([]);
  });

  it("disables Override with the policy's reason when it is not permitted", () => {
    show(makeCase(4, 'Blocked', { override: REFUSED }));
    expect(text('.verdict')).toEqual(['Uphold block', 'Override']);
    expect(text('.meaning')).toEqual(['The block is upheld.', 'The action proceeds against the block.']);
    expect(button('.verdict--override').disabled).toBeTrue();
    expect(button('.verdict--reject').disabled).toBeFalse();
    expect(text('.override-reason--refused')).toEqual([REFUSED.reason]);
    click('.verdict--override');
    expect(el().querySelector('.verdict--chosen')).toBeNull();
  });

  it('shows on what ground an override would rest, before anyone clicks', () => {
    show(makeCase(4, 'Blocked', { override: PERMITTED }));
    expect(text('.ground-who')).toEqual(['Permitted for a supervisor, under policy rule exam-board']);
    expect(text('.ground-exception')).toEqual(['Ground: Art. 5(1)(f): medical or safety reasons']);
    expect(text('.ground-reason')).toEqual(['Conditions: State the purpose in the notes.']);
    http.expectNone(`${BASE}/cases/4/review`);
  });

  it('disables Override, with the reason, for a reviewer whose role the policy does not name', () => {
    show(makeCase(4, 'Blocked', { override: PERMITTED }));
    chooseReviewer('rev-supervisor');
    expect(button('.verdict--override').disabled).toBeFalse();
    click('.verdict--override');
    writeNotes('Medical purpose documented.');
    expect(button('.submit').disabled).toBeFalse();
    chooseReviewer('rev-scholar');
    expect(button('.verdict--override').disabled).toBeTrue();
    expect(text('.override-role')).toEqual([
      'Only a supervisor may override this block (the chosen reviewer is a domain reviewer).',
    ]);
    expect(button('.submit').disabled).toBeTrue();
    submit();
    http.expectNone(`${BASE}/cases/4/review`);
  });

  it('treats a Blocked case with no override status as not overridable', () => {
    show(makeCase(4, 'Blocked', { override: null }));
    expect(button('.verdict--override').disabled).toBeTrue();
  });

  it('needs a reviewer and a verdict before it records anything', () => {
    show(makeCase(3, 'Needs Review'));
    expect(button('.submit').disabled).toBeTrue();
    click('.verdict--approve');
    expect(button('.submit').disabled).toBeTrue();
    chooseReviewer('rev-scholar');
    expect(button('.submit').disabled).toBeFalse();
    expect(text('.field span')[1]).toBe('Notes (optional)');
    submit();
    const post = http.expectOne(`${BASE}/cases/3/review`);
    expect(post.request.body).toEqual({ reviewer_id: 'rev-scholar', verdict: 'approve', notes: '' });
    post.flush(makeCase(3, 'Needs Review', { state: 'reviewed', allowed_verdicts: [] }));
    answerReload();
  });

  it('always sends the notes, also for a rejection', () => {
    show(makeCase(4, 'Blocked', { override: REFUSED }));
    chooseReviewer('rev-scholar');
    click('.verdict--reject');
    writeNotes('Upheld: no exception applies.');
    submit();
    expect(http.expectOne(`${BASE}/cases/4/review`).request.body).toEqual({
      reviewer_id: 'rev-scholar',
      verdict: 'reject',
      notes: 'Upheld: no exception applies.',
    });
    expect(button('.submit').textContent?.trim()).toBe('Recording…');
    http.match(() => true).forEach((r) => r.flush(r.request.method === 'POST' ? makeCase(4, 'Blocked') : []));
  });

  it('requires notes for an override and asks for confirmation before sending it', () => {
    show(makeCase(4, 'Blocked', { override: PERMITTED }));
    expect(text('.ground-who')).toEqual(['Permitted for a supervisor, under policy rule exam-board']);
    chooseReviewer('rev-supervisor');
    click('.verdict--override');
    expect(text('.field span')[1]).toBe('Notes (required)');
    expect(button('.submit').disabled).toBeTrue();
    writeNotes('   ');
    expect(button('.submit').disabled).toBeTrue();
    writeNotes('Exam board exception, ref 12.');
    submit();
    http.expectNone(`${BASE}/cases/4/review`);
    expect(text('.confirm-warning')[0]).toContain("proceed against the agent's block");
    click('.cancel');
    expect(el().querySelector('.confirm-warning')).toBeNull();
    submit();
    submit();
    expect(http.expectOne(`${BASE}/cases/4/review`).request.body).toEqual({
      reviewer_id: 'rev-supervisor',
      verdict: 'override',
      notes: 'Exam board exception, ref 12.',
    });
    http.match(() => true).forEach((r) => r.flush(r.request.method === 'POST' ? makeCase(4, 'Blocked') : []));
  });

  for (const [status, detail, shown] of [
    [403, "The override policy does not let the role 'domain_reviewer' override this block.", "Not permitted: The override policy does not let the role 'domain_reviewer' override this block."],
    [409, 'case 4 has already been reviewed', 'Not possible: case 4 has already been reviewed.'],
    [422, 'an override needs notes giving its justification', 'Missing or invalid: an override needs notes giving its justification.'],
    [422, [{ loc: ['body', 'notes'], msg: 'Input should be a valid string' }], 'Missing or invalid: Input should be a valid string.'],
  ] as const) {
    it(`shows a ${status} refusal in words and keeps what was entered (${typeof detail})`, () => {
      show(makeCase(4, 'Blocked', { override: PERMITTED }));
      chooseReviewer('rev-supervisor');
      click('.verdict--override');
      writeNotes('Because.');
      submit();
      submit();
      http.expectOne(`${BASE}/cases/4/review`).flush({ detail }, { status, statusText: 'Refused' });
      form.detectChanges();
      expect(text('.submit-error')).toEqual([shown]);
      expect((el().querySelector('.notes') as HTMLTextAreaElement).value).toBe('Because.');
      expect(el().querySelector('.verdict--chosen')?.textContent?.trim()).toBe('Override');
      expect(el().querySelector('.confirm-warning')).toBeNull();
      http.expectNone((r) => r.url === `${BASE}/cases`);
    });
  }

  it('says when the agent cannot be reached', () => {
    show(makeCase(3, 'Needs Review'));
    chooseReviewer('rev-scholar');
    click('.verdict--reject');
    expect(button('.submit').disabled).toBeTrue();
    writeNotes('Stopped: no details given.');
    submit();
    http.expectOne(`${BASE}/cases/3/review`).error(new ProgressEvent('error'), { status: 0 });
    form.detectChanges();
    expect(text('.submit-error')[0]).toContain('Cannot reach the agent');
  });

  it('starts afresh for another case and keeps the reviewer', () => {
    show(makeCase(3, 'Needs Review'));
    chooseReviewer('rev-scholar');
    click('.verdict--reject');
    writeNotes('n');
    show(makeCase(5, 'Needs Review'));
    expect(el().querySelector('.verdict--chosen')).toBeNull();
    expect((el().querySelector('.notes') as HTMLTextAreaElement).value).toBe('');
    expect((el().querySelector('.reviewer') as HTMLSelectElement).value).toBe('rev-scholar');
  });

  it('holds automatic reloads while a review is in hand, and releases them when done', () => {
    const service = TestBed.inject(CaseService);
    show(makeCase(3, 'Needs Review'));
    expect(service.editing()).toBeFalse();
    click('.verdict--reject');
    expect(service.editing()).toBeTrue();
    show(makeCase(5, 'Needs Review'));
    expect(service.editing()).toBeFalse();
    writeNotes('Thinking about it.');
    expect(service.editing()).toBeTrue();
    form.destroy();
    expect(service.editing()).toBeFalse();
  });

  it('says that a review never changes the decision', () => {
    show(makeCase(3, 'Needs Review'));
    expect(text('.note')).toEqual(["A review is recorded beside the agent's decision; it never changes it."]);
  });
});
