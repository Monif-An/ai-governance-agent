import { Component, computed, inject } from '@angular/core';

import { CaseService } from '../../services/case.service';

/** A share (0..1) as a whole percentage; a dash when there is nothing to divide by. */
export function percentText(share: number | null | undefined): string {
  return share === null || share === undefined ? '–' : `${Math.round(share * 100)} %`;
}

/**
 * The API's figures over every case in the store (GET /stats). Nothing is counted
 * here, so the strip shows exactly what the store records. The three
 * problem-statement metrics are evaluation results (they need ground truth), so
 * they are not here.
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
    return {
      total: s.total,
      needsReview: s.by_label['Needs Review'] ?? 0,
      needsReviewShare: s.total ? (s.by_label['Needs Review'] ?? 0) / s.total : null,
      blocked: s.by_label['Blocked'] ?? 0,
      blockedShare: s.blocked_share,
      pending: s.by_state['pending'] ?? 0,
      compliance: s.oversight_compliance,
    };
  });

  readonly percentText = percentText;
}
