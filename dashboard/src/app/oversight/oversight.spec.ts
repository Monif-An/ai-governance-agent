import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { Type } from '@angular/core';
import { ComponentFixture, TestBed, discardPeriodicTasks, fakeAsync, tick } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';

import { API_BASE_URL } from '../api.config';
import { Case } from '../models/case.model';
import { CaseService } from '../services/case.service';
import { makeCase } from '../testing/case.fixture';
import { makeStats } from '../testing/stats.fixture';
import { AlertBannerComponent } from './alert-banner/alert-banner.component';
import { CaseQueueComponent } from './case-queue/case-queue.component';
import { KpiStripComponent, percentText } from './kpi-strip/kpi-strip.component';
import { OversightPageComponent, REFRESH_INTERVAL_MS, caseIdFromQuery } from './oversight-page/oversight-page.component';

const BASE = 'http://api.test';

function cases(): Case[] {
  return [
    makeCase(4, 'Blocked', {
      intent: 'proctoring_flag',
      leading_citation: { rule_id: 'EU-5(f)-0103-R01', framework: 'EU_AI_ACT', source_anchor: 'EU-Art5(1)(f)' },
    }),
    makeCase(3, 'Needs Review', {
      domain: 'healthcare',
      intent: 'triage_decision',
      source_text: 'The ward system put patients in order of urgency.',
      intent_confidence: 0.66,
      below_threshold: false,
    }),
    makeCase(2, 'Needs Review', { below_threshold: true, source_text: 'The system updated the record.', intent_confidence: 0.42 }),
    makeCase(1, 'Safe', { intent: 'feedback_generation', leading_citation: null }),
  ];
}

describe('the oversight page', () => {
  let http: HttpTestingController;
  let service: CaseService;

  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [OversightPageComponent],
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        provideRouter([
          { path: 'queue', component: OversightPageComponent },
          { path: '', children: [] },
        ]),
        { provide: API_BASE_URL, useValue: BASE },
      ],
    });
    http = TestBed.inject(HttpTestingController);
    service = TestBed.inject(CaseService);
  });

  afterEach(() => {
    // The panel's own reads (reviewers, explanations) are checked in case-panel.spec.ts.
    http
      .match((r) => r.url === `${BASE}/reviewers` || r.url.endsWith('/explanation'))
      .forEach((r) => r.flush(r.request.url.endsWith('/reviewers') ? [] : { summary: '', citations: [], total_cited: 0 }));
    http.match((r) => r.url === `${BASE}/stats`).forEach((r) => r.flush(makeStats()));
    http.verify();
  });

  /** Answer the pair of requests a load makes: the filtered queue and the whole store. */
  function respond(filtered: Case[], all: Case[] = cases()): void {
    http.match((r) => r.url === `${BASE}/stats`).forEach((r) => r.flush(makeStats()));
    const requests = http.match((r) => r.url === `${BASE}/cases`);
    expect(requests.length).toBe(2);
    for (const r of requests) {
      r.flush(r.request.params.keys().length > 0 ? filtered : all);
    }
  }

  function render<T>(component: Type<T>): ComponentFixture<T> {
    const fixture = TestBed.createComponent(component);
    fixture.detectChanges();
    return fixture;
  }

  function text(fixture: ComponentFixture<unknown>, selector: string): string[] {
    const nodes: NodeListOf<HTMLElement> = fixture.nativeElement.querySelectorAll(selector);
    return Array.from(nodes).map((n) => n.textContent?.trim() ?? '');
  }

  it('loads the pending queue when it opens, and shows only what the API returned', () => {
    const page = render(OversightPageComponent);
    const pending = cases().filter((c) => c.state === 'pending');
    respond(pending);
    page.detectChanges();
    expect(text(page, '.case-row .ref')).toEqual(['C-4', 'C-3', 'C-2']);
    expect(page.nativeElement.textContent).not.toContain('ED-102');
    expect(text(page, '.hint')).toEqual(['Select a case in the queue to see it here.']);
  });

  it('labels every decision in the thesis vocabulary, colour paired with text', () => {
    const queue = render(CaseQueueComponent);
    service.load();
    respond(cases());
    queue.detectChanges();
    const chips: HTMLElement[] = Array.from(queue.nativeElement.querySelectorAll('.case-row .chip'));
    expect(chips.map((c) => c.textContent?.trim())).toEqual(['Blocked', 'Needs Review', 'Needs Review', 'Safe']);
    expect(chips.map((c) => c.className)).toEqual([
      'chip chip--blocked',
      'chip chip--needs-review',
      'chip chip--needs-review',
      'chip chip--safe',
    ]);
  });

  it('shows the reason, the deciding provision, free text and low confidence', () => {
    const queue = render(CaseQueueComponent);
    service.load();
    respond(cases());
    queue.detectChanges();
    expect(text(queue, '.provision .anchor')[0]).toBe('EU-Art5(1)(f)');
    expect(text(queue, '.provision .none')).toEqual(['none cited']);
    expect(text(queue, '.badge--text')).toEqual(['free text 0.66', 'free text 0.42']);
    expect(text(queue, '.badge--low')).toEqual(['low confidence']);
    expect(text(queue, '.reason')).toEqual([
      'Prohibited by the cited rule',
      'Human oversight required',
      'Human oversight required',
      'Cited rules satisfied',
    ]);
    expect(text(queue, '.state')).toEqual(['Awaiting review', 'Awaiting review', 'Awaiting review', 'No review needed']);
  });

  it('sends the state tab, decision, domain and rule to the API', () => {
    const queue = render(CaseQueueComponent);
    const el: HTMLElement = queue.nativeElement;

    (Array.from(el.querySelectorAll('.tab')) as HTMLButtonElement[])[2].click();
    const all = http.match((r) => r.url === `${BASE}/cases`);
    expect(all.map((r) => r.request.params.keys())).toEqual([[], []]);
    all.forEach((r) => r.flush([]));

    const decision = el.querySelector('.filter-decision') as HTMLSelectElement;
    decision.value = 'Blocked';
    decision.dispatchEvent(new Event('change'));
    http.expectOne((r) => r.params.get('decision') === 'Blocked').flush([]);
    http.expectOne((r) => r.url === `${BASE}/cases` && r.params.keys().length === 0).flush([]);

    queue.detectChanges();
    const domain = el.querySelector('.filter-domain') as HTMLSelectElement;
    domain.value = 'healthcare';
    domain.dispatchEvent(new Event('change'));
    http.expectOne((r) => r.params.get('domain') === 'healthcare').flush([]);
    http.expectOne((r) => r.url === `${BASE}/cases` && r.params.keys().length === 0).flush([]);

    const rule = el.querySelector('.filter-rule') as HTMLInputElement;
    rule.value = 'EU-5(f)-0103-R01';
    rule.dispatchEvent(new Event('input'));
    (el.querySelector('.rule-search') as HTMLFormElement).dispatchEvent(new Event('submit'));
    http.expectOne((r) => r.params.get('rule') === 'EU-5(f)-0103-R01').flush([]);
    http.expectOne((r) => r.url === `${BASE}/cases` && r.params.keys().length === 0).flush([]);
    expect(service.filters()).toEqual({ state: 'all', decision: 'Blocked', domain: 'healthcare', rule: 'EU-5(f)-0103-R01' });

    queue.detectChanges();
    (el.querySelector('.clear-rule') as HTMLButtonElement).click();
    expect(service.filters().rule).toBeNull();
    http.match(() => true).forEach((r) => r.flush([]));
  });

  it('sorts on screen without asking the API again', () => {
    const queue = render(CaseQueueComponent);
    service.load();
    respond(cases());
    queue.detectChanges();
    const sort = queue.nativeElement.querySelector('.sort') as HTMLSelectElement;
    sort.value = 'intent';
    sort.dispatchEvent(new Event('change'));
    queue.detectChanges();
    expect(text(queue, '.case-row .intent')).toEqual([
      'feedback_generation',
      'grade_override',
      'proctoring_flag',
      'triage_decision',
    ]);
    http.expectNone(() => true);
  });

  it('selects a case by click or Enter and shows it beside the queue', () => {
    const page = render(OversightPageComponent);
    respond(cases());
    page.detectChanges();
    const rows: HTMLElement[] = Array.from(page.nativeElement.querySelectorAll('.case-row'));
    rows[1].click();
    page.detectChanges();
    expect(service.selectedId()).toBe(3);
    expect(rows[1].getAttribute('aria-selected')).toBe('true');
    expect(text(page, '.panel h2')[0]).toContain('C-3');
    expect(text(page, '.panel .source')).toEqual(['The ward system put patients in order of urgency.']);
    rows[0].dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter' }));
    page.detectChanges();
    expect(text(page, '.panel')[0]).toContain('EU-Art5(1)(f)');
  });

  it('says when the agent is unreachable, and when nothing matches', () => {
    const queue = render(CaseQueueComponent);
    service.load();
    http.match(() => true).forEach((r) => r.cancelled || r.error(new ProgressEvent('error'), { status: 0 }));
    queue.detectChanges();
    expect(text(queue, '.message--error')[0]).toContain('Cannot reach the agent');

    (queue.nativeElement.querySelector('.refresh') as HTMLButtonElement).click();
    queue.detectChanges();
    expect(text(queue, '.message')).toEqual(['Loading cases…']);
    respond([]);
    queue.detectChanges();
    expect(text(queue, '.message--empty')).toEqual(['No cases match these filters.']);
  });

  it("shows the API's figures on the KPI strip, oversight compliance with its parts", () => {
    const kpis = render(KpiStripComponent);
    expect(text(kpis, '.kpi-total')).toEqual(['–']);
    service.load();
    http.match((r) => r.url === `${BASE}/cases`).forEach((r) => r.flush(cases()));
    http.expectOne(`${BASE}/stats`).flush(makeStats());
    kpis.detectChanges();
    expect(text(kpis, '.kpi-total')).toEqual(['15']);
    expect(text(kpis, '.kpi-review')).toEqual(['8']);
    expect(text(kpis, '.kpi-review-share')).toEqual(['53 % of cases']);
    expect(text(kpis, '.kpi-blocked')).toEqual(['4']);
    expect(text(kpis, '.kpi-blocked-share')).toEqual(['27 % of cases']);
    expect(text(kpis, '.kpi-safe')).toEqual(['3']);
    expect(text(kpis, '.kpi-safe-share')).toEqual(['20 % of cases']);
    expect(text(kpis, '.kpi-pending')).toEqual(['12']);
    expect(text(kpis, '.kpi-card--pending .kpi-label')).toEqual(['Waiting for a human']);
    expect(text(kpis, '.kpi-card--compliance .kpi-label')).toEqual(['Human decisions complete']);
    expect(text(kpis, '.kpi-compliance')).toEqual(['3 of 15']);
    expect(text(kpis, '.kpi-compliance-share')).toEqual(['20 % of cases']);
    expect(text(kpis, '.kpi-definition')[0]).toContain('not breaches');
    expect(kpis.nativeElement.textContent).not.toContain('Awaiting review');
    expect(kpis.nativeElement.textContent).not.toContain('Oversight compliance');
    expect(kpis.nativeElement.querySelector('.kpi-card--compliance').getAttribute('title')).toContain(
      'plus reviewed cases',
    );
  });

  it('counts nothing itself: the strip follows the API even when the cases say otherwise', () => {
    const kpis = render(KpiStripComponent);
    service.load();
    http.match((r) => r.url === `${BASE}/cases`).forEach((r) => r.flush(cases()));
    http.expectOne(`${BASE}/stats`).flush(
      makeStats({
        total: 0,
        by_label: { Safe: 0, 'Needs Review': 0, Blocked: 0 },
        by_state: { not_required: 0, pending: 0, reviewed: 0 },
        flagged_share: null,
        blocked_share: null,
        oversight_compliance: { value: null, numerator: 0, denominator: 0, definition: 'd' },
      }),
    );
    kpis.detectChanges();
    expect(text(kpis, '.kpi-total')).toEqual(['0']);
    expect(text(kpis, '.kpi-compliance')).toEqual(['0 of 0']);
    expect(text(kpis, '.kpi-compliance-share')).toEqual(['– of cases']);
    expect(text(kpis, '.kpi-review-share')).toEqual(['– of cases']);
  });

  it('opens the Safe cases in the queue from their card', () => {
    const kpis = render(KpiStripComponent);
    service.load();
    respond([], cases());
    kpis.detectChanges();
    (kpis.nativeElement.querySelector('.show-safe') as HTMLButtonElement).click();
    expect(service.filters()).toEqual({ state: 'all', decision: 'Safe', domain: null, rule: null });
    const filtered = http.match((r) => r.url === `${BASE}/cases` && r.params.get('decision') === 'Safe');
    expect(filtered.length).toBe(1);
    expect(filtered[0].request.params.has('state')).toBeFalse();
    filtered[0].flush([cases()[3]]);
    http.match((r) => r.url === `${BASE}/cases`).forEach((r) => r.flush(cases()));
  });

  it('says when the figures cannot be read, and keeps the queue', () => {
    const page = render(OversightPageComponent);
    http.match((r) => r.url === `${BASE}/cases`).forEach((r) => r.flush(cases()));
    http.expectOne(`${BASE}/stats`).flush({ detail: 'boom' }, { status: 500, statusText: 'Error' });
    page.detectChanges();
    expect(text(page, '.kpi-error')).toEqual(["Figures unavailable: The agent's API answered 500: boom"]);
    expect(text(page, '.case-row .ref').length).toBe(4);
  });

  it('raises the newest pending case in the banner, and opens it', () => {
    const banner = render(AlertBannerComponent);
    expect(banner.nativeElement.querySelector('.alert')).toBeNull();
    service.load();
    respond([], cases());
    banner.detectChanges();
    expect(text(banner, '.alert .text')[0]).toContain('C-4');
    expect(text(banner, '.alert .text')[0]).toContain('EU-Art5(1)(f)');
    expect(banner.nativeElement.querySelector('.alert--blocked')).toBeTruthy();
    (banner.nativeElement.querySelector('.open') as HTMLButtonElement).click();
    expect(service.selectedId()).toBe(4);
  });

  it('hides the banner when nothing is pending', () => {
    const banner = render(AlertBannerComponent);
    service.load();
    respond([], [makeCase(1, 'Safe')]);
    banner.detectChanges();
    expect(banner.nativeElement.querySelector('.alert')).toBeNull();
  });
  it('opens the case named in the URL, and writes the selection back to it', async () => {
    const harness = await RouterTestingHarness.create();
    await harness.navigateByUrl('/queue?case=3', OversightPageComponent);
    respond(cases());
    harness.detectChanges();
    expect(service.selectedId()).toBe(3);
    service.select(4);
    harness.detectChanges();
    await harness.fixture.whenStable();
    expect(TestBed.inject(Router).url).toBe('/queue?case=4');
    service.select(null);
    harness.detectChanges();
    await harness.fixture.whenStable();
    expect(TestBed.inject(Router).url).toBe('/queue');
  });

  it('reloads the cases and figures every 30 s while visible, keeping selection and filters', fakeAsync(() => {
    const page = render(OversightPageComponent);
    respond(cases());
    service.select(3);
    service.setFilters({ domain: 'healthcare' });
    respond(cases());
    page.detectChanges();
    expect(text(page, '.updated')[0]).toMatch(/^Updated \d{2}:\d{2}:\d{2} · refreshes every 30 s$/);
    tick(REFRESH_INTERVAL_MS - 1);
    http.expectNone((r) => r.url === `${BASE}/cases`);
    tick(1);
    const reload = http.match((r) => r.url === `${BASE}/cases`);
    expect(reload.length).toBe(2);
    expect(reload.some((r) => r.request.params.get('domain') === 'healthcare')).toBeTrue();
    reload.forEach((r) => r.flush(cases()));
    expect(service.selectedId()).toBe(3);
    page.destroy();
    discardPeriodicTasks();
  }));

  it('does not reload while a review is in hand, nor while the tab is hidden', fakeAsync(() => {
    const page = render(OversightPageComponent);
    respond(cases());
    service.setEditing(true);
    tick(REFRESH_INTERVAL_MS);
    http.expectNone((r) => r.url === `${BASE}/cases`);
    service.setEditing(false);
    const hidden = spyOnProperty(document, 'visibilityState', 'get').and.returnValue('hidden');
    tick(REFRESH_INTERVAL_MS);
    http.expectNone((r) => r.url === `${BASE}/cases`);
    hidden.and.returnValue('visible');
    tick(REFRESH_INTERVAL_MS);
    respond(cases());
    page.destroy();
    discardPeriodicTasks();
  }));

  it('accepts only a positive whole number as the case in the URL', () => {
    expect(caseIdFromQuery('12')).toBe(12);
    expect([null, '', '0', '-3', '1.5', 'C-12', '12abc'].map(caseIdFromQuery)).toEqual([
      null, null, null, null, null, null, null,
    ]);
  });
  it('writes a share as a whole percentage, and nothing as a dash', () => {
    expect([0, 0.2, 4 / 15, 0.995, 1, null, undefined].map(percentText)).toEqual([
      '0 %', '20 %', '27 %', '100 %', '100 %', '–', '–',
    ]);
  });
});
