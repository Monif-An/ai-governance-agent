import { Component, computed, inject } from '@angular/core';

import { CaseService } from '../../services/case.service';

/** A share (0..1) as a whole percentage; a dash when there is nothing to divide by. */
export function percentText(share: number | null | undefined): string {
  return share === null || share === undefined ? '–' : `${Math.round(share * 100)} %`;
}

/**
 * The API's figures over every case in the store (GET /stats), in the reviewer's words.
 * Nothing is counted here, so the strip shows exactly what the store records. The three
 * problem-statement metrics are evaluation results (they need ground truth), so they are
 * not here.
 */
@Component({
  selector: 'app-kpi-strip',
  standalone: true,
  templateUrl: './kpi-strip.component.html',
  styleUrls: ['./kpi-strip.component.css'],
})
export class KpiStripComponent {
  readonly service = inject(CaseService);

  readonly figures = computed(() => {
    const s = this.service.stats();
    if (s === null) return null;
    const share = (n: number) => (s.total ? n / s.total : null);
    const safe = s.by_label['Safe'] ?? 0;
    const needsReview = s.by_label['Needs Review'] ?? 0;
    return {
      total: s.total,
      safe,
      safeShare: share(safe),
      needsReview,
      needsReviewShare: share(needsReview),
      blocked: s.by_label['Blocked'] ?? 0,
      blockedShare: s.blocked_share,
      waiting: s.by_state['pending'] ?? 0,
      // Shown as "Human decisions complete": the API's oversight compliance, unchanged.
      complete: s.oversight_compliance,
    };
  });

  readonly percentText = percentText;

  /** Open the Safe cases in the queue: they are never pending, so not in the default view. */
  showSafe(): void {
    this.service.setFilters({ state: 'all', decision: 'Safe' });
  }
}
