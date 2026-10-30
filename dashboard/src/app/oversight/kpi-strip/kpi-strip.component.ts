import { Component, computed, inject } from '@angular/core';

import { CaseService } from '../../services/case.service';

/**
 * Operational counts over every case in the store. The three problem-statement
 * metrics are evaluation results (they need ground truth), so they are not here;
 * a compliance figure arrives with the API's statistics endpoint.
 */
@Component({
  selector: 'app-kpi-strip',
  standalone: true,
  templateUrl: './kpi-strip.component.html',
  styleUrls: ['./kpi-strip.component.css'],
})
export class KpiStripComponent {
  private readonly service = inject(CaseService);

  readonly counts = computed(() => {
    const cases = this.service.allCases();
    return {
      total: cases.length,
      needsReview: cases.filter((c) => c.decision.status_label === 'Needs Review').length,
      blocked: cases.filter((c) => c.decision.status_label === 'Blocked').length,
      pending: cases.filter((c) => c.state === 'pending').length,
    };
  });
}
