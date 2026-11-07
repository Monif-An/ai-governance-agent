import { DatePipe } from '@angular/common';
import { Component, OnInit, computed, inject } from '@angular/core';
import { RouterLink } from '@angular/router';

import { AuditEvent, AuditEventKind } from '../../models/audit.model';
import { AuditTrailService } from '../../services/audit-trail.service';
import { ReviewerService } from '../../services/reviewer.service';
import { chipClass, verdictText } from '../../oversight/case-display';

const MVP_DOMAINS = ['education', 'healthcare'];

const EVENT_TEXT: Record<AuditEventKind, string> = {
  case_created: 'Agent decided',
  review_recorded: 'Review recorded',
  review_refused: 'Review refused',
};

export function eventText(kind: AuditEventKind): string {
  return EVENT_TEXT[kind];
}

/** Whether the human agreed with the agent, in words; nothing for the agent's own event. */
export function agreementText(e: AuditEvent): string {
  if (e.agrees_with_agent === null) return '';
  return e.agrees_with_agent ? 'Agrees' : 'Departs';
}

/** The live audit trail (append-only), filtered through the API and exportable. */
@Component({
  selector: 'app-audit-trail',
  standalone: true,
  imports: [DatePipe, RouterLink],
  templateUrl: './audit-trail.component.html',
  styleUrls: ['./audit-trail.component.css'],
})
export class AuditTrailComponent implements OnInit {
  readonly trail = inject(AuditTrailService);
  readonly reviewers = inject(ReviewerService);

  readonly kinds: { value: AuditEventKind; text: string }[] = [
    { value: 'case_created', text: EVENT_TEXT.case_created },
    { value: 'review_recorded', text: EVENT_TEXT.review_recorded },
    { value: 'review_refused', text: EVENT_TEXT.review_refused },
  ];
  readonly domains = computed(() => {
    const seen = this.trail.events().map((e) => e.domain);
    const chosen = this.trail.filters().domain;
    return [...new Set([...MVP_DOMAINS, ...seen, ...(chosen ? [chosen] : [])])].sort();
  });
  readonly reviewerName = computed(() => {
    const names = new Map(this.reviewers.reviewers().map((r) => [r.id, r.name]));
    return (id: string | null) => (id ? (names.get(id) ?? id) : '');
  });

  /** One plain sentence per column shown on this page. */
  readonly columnHelp: { column: string; meaning: string }[] = [
    { column: 'Time', meaning: 'When it happened, in your local time (the export gives the same moment in UTC).' },
    { column: 'Event', meaning: 'Agent decided: a case was submitted and decided. Review recorded: a person decided. Review refused: a person tried and the system refused.' },
    { column: 'Case', meaning: 'The case number; click it to open the case on the review queue.' },
    { column: 'Domain · intent', meaning: 'The area (education, healthcare …) and what the AI wanted to do.' },
    { column: "Agent's decision", meaning: 'Safe, Needs Review or Blocked. A review never changes it.' },
    { column: 'Deciding provision', meaning: 'The article, and the framework it belongs to, that decided the case.' },
    { column: 'Reviewer', meaning: 'Who reviewed (or tried to), and their role.' },
    { column: 'Verdict', meaning: 'What the reviewer decided, or tried to decide.' },
    { column: 'Agreement', meaning: "Whether the reviewer kept the agent's decision (only where the agent decided: Safe or Blocked)." },
    { column: 'Override policy', meaning: "The organisation's rule that allowed an override." },
    { column: 'Refused', meaning: 'Why the system refused an attempt, with its status.' },
    { column: 'Notes', meaning: "The reviewer's own words, also for a refused attempt." },
  ];

  readonly chipClass = chipClass;
  readonly eventText = eventText;
  readonly agreementText = agreementText;
  readonly verdictText = verdictText;

  ngOnInit(): void {
    this.reviewers.load();
    this.trail.load();
  }

  setEvent(value: string): void {
    this.trail.setFilters({ event: value ? (value as AuditEventKind) : null });
  }

  setDomain(value: string): void {
    this.trail.setFilters({ domain: value || null });
  }

  setReviewer(value: string): void {
    this.trail.setFilters({ reviewer_id: value || null });
  }
}
