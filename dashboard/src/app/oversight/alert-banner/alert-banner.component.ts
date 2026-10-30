import { Component, computed, inject } from '@angular/core';

import { CaseService } from '../../services/case.service';
import { caseRef, chipClass } from '../case-display';

/** The newest case still waiting for a human (Needs Review or Blocked). */
@Component({
  selector: 'app-alert-banner',
  standalone: true,
  templateUrl: './alert-banner.component.html',
  styleUrls: ['./alert-banner.component.css'],
})
export class AlertBannerComponent {
  readonly service = inject(CaseService);

  readonly newest = computed(() => {
    const pending = this.service.allCases().filter((c) => c.state === 'pending');
    return pending.reduce<(typeof pending)[number] | null>(
      (best, c) => (best === null || c.id > best.id ? c : best),
      null,
    );
  });

  readonly caseRef = caseRef;
  readonly chipClass = chipClass;
}
