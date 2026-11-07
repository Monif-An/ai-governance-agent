import { Component, computed, inject, signal } from '@angular/core';
import { DatePipe, DecimalPipe } from '@angular/common';

import { CaseState, DECISION_LABELS, DecisionLabel } from '../../models/case.model';
import { CaseService } from '../../services/case.service';
import { SortKey, caseRef, chipClass, reasonText, sortCases, stateText } from '../case-display';

const MVP_DOMAINS = ['education', 'healthcare'];

@Component({
  selector: 'app-case-queue',
  standalone: true,
  imports: [DatePipe, DecimalPipe],
  templateUrl: './case-queue.component.html',
  styleUrls: ['./case-queue.component.css'],
})
export class CaseQueueComponent {
  readonly service = inject(CaseService);

  readonly labels = DECISION_LABELS;
  readonly states: { value: CaseState | 'all'; text: string }[] = [
    { value: 'pending', text: 'Pending' },
    { value: 'reviewed', text: 'Reviewed' },
    { value: 'all', text: 'All' },
  ];
  readonly sortKeys: { value: SortKey; text: string }[] = [
    { value: 'newest', text: 'Newest first' },
    { value: 'severity', text: 'Most severe first' },
    { value: 'domain', text: 'Domain' },
    { value: 'intent', text: 'Intent' },
  ];

  readonly sortKey = signal<SortKey>('newest');
  readonly ruleQuery = signal('');
  readonly rows = computed(() => sortCases(this.service.cases(), this.sortKey()));
  readonly domains = computed(() =>
    [...new Set([...MVP_DOMAINS, ...this.service.allCases().map((c) => c.domain)])].sort(),
  );

  readonly caseRef = caseRef;
  readonly chipClass = chipClass;
  readonly reasonText = reasonText;
  readonly stateText = stateText;

  setState(state: CaseState | 'all'): void {
    this.service.setFilters({ state });
  }

  setDecision(value: string): void {
    this.service.setFilters({ decision: value ? (value as DecisionLabel) : null });
  }

  setDomain(value: string): void {
    this.service.setFilters({ domain: value || null });
  }

  searchRule(): void {
    this.service.setFilters({ rule: this.ruleQuery().trim() || null });
  }

  clearRule(): void {
    this.ruleQuery.set('');
    this.service.setFilters({ rule: null });
  }

  setSort(value: string): void {
    this.sortKey.set(value as SortKey);
  }
}
