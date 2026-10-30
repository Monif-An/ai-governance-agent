import { Component, OnInit, effect, inject } from '@angular/core';
import { ActivatedRoute, Router } from '@angular/router';

import { CaseService } from '../../services/case.service';
import { AlertBannerComponent } from '../alert-banner/alert-banner.component';
import { CaseQueueComponent } from '../case-queue/case-queue.component';
import { caseRef, chipClass } from '../case-display';
import { KpiStripComponent } from '../kpi-strip/kpi-strip.component';

/** The case id in `/queue?case=<id>`, or null when absent or not a positive integer. */
export function caseIdFromQuery(raw: string | null): number | null {
  if (raw === null || !/^\d+$/.test(raw)) return null;
  const id = Number(raw);
  return id > 0 ? id : null;
}

/** The oversight page (thesis Fig. 6.2): banner, KPIs, queue, selected case. */
@Component({
  selector: 'app-oversight-page',
  standalone: true,
  imports: [AlertBannerComponent, KpiStripComponent, CaseQueueComponent],
  templateUrl: './oversight-page.component.html',
  styleUrls: ['./oversight-page.component.css'],
})
export class OversightPageComponent implements OnInit {
  readonly service = inject(CaseService);
  private readonly router = inject(Router);
  private readonly route = inject(ActivatedRoute);
  readonly caseRef = caseRef;
  readonly chipClass = chipClass;

  constructor() {
    // The selected case lives in the URL too, so a reload or a shared link reopens it.
    const fromUrl = caseIdFromQuery(this.route.snapshot.queryParamMap.get('case'));
    if (fromUrl !== null) this.service.select(fromUrl);
    effect(() => {
      const id = this.service.selectedId();
      void this.router.navigate([], {
        relativeTo: this.route,
        queryParams: { case: id },
        queryParamsHandling: 'merge',
        replaceUrl: true,
      });
    });
  }

  ngOnInit(): void {
    this.service.load();
  }
}
