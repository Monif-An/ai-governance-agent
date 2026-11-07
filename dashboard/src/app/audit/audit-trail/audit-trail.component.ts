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
