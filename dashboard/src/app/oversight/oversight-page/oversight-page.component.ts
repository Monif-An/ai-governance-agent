import { DOCUMENT } from '@angular/common';
import { Component, NgZone, OnDestroy, OnInit, effect, inject } from '@angular/core';
import { ActivatedRoute, Router } from '@angular/router';

import { CaseService } from '../../services/case.service';
import { AlertBannerComponent } from '../alert-banner/alert-banner.component';
import { CasePanelComponent } from '../case-panel/case-panel.component';
import { CaseQueueComponent } from '../case-queue/case-queue.component';
import { KpiStripComponent } from '../kpi-strip/kpi-strip.component';

/** The case id in `/queue?case=<id>`, or null when absent or not a positive integer. */
export function caseIdFromQuery(raw: string | null): number | null {
  if (raw === null || !/^\d+$/.test(raw)) return null;
  const id = Number(raw);
  return id > 0 ? id : null;
}

/** How often the page reloads the cases and figures on its own, while it is visible. */
export const REFRESH_INTERVAL_MS = 30_000;

/** The oversight page (thesis Fig. 6.2): banner, KPIs, queue, selected case. */
@Component({
  selector: 'app-oversight-page',
  standalone: true,
  imports: [AlertBannerComponent, KpiStripComponent, CaseQueueComponent, CasePanelComponent],
  templateUrl: './oversight-page.component.html',
  styleUrls: ['./oversight-page.component.css'],
})
export class OversightPageComponent implements OnInit, OnDestroy {
  readonly service = inject(CaseService);
  private readonly document = inject(DOCUMENT);
  private readonly zone = inject(NgZone);
  private timer: ReturnType<typeof setInterval> | null = null;
  private readonly router = inject(Router);
  private readonly route = inject(ActivatedRoute);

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
    // New cases and figures without a click; never while the tab is hidden or a
    // reviewer is mid-review (the selection and filters are kept either way).
    // The timer runs outside Angular's zone, so the page still counts as stable between
    // reloads; each reload steps back in.
    this.zone.runOutsideAngular(() => {
      this.timer = setInterval(() => {
        if (this.document.visibilityState === 'visible') {
          this.zone.run(() => this.service.refreshIfIdle());
        }
      }, REFRESH_INTERVAL_MS);
    });
  }

  ngOnDestroy(): void {
    if (this.timer !== null) clearInterval(this.timer);
  }
}
