import { Component, OnInit, inject } from '@angular/core';

import { CaseService } from '../../services/case.service';
import { AlertBannerComponent } from '../alert-banner/alert-banner.component';
import { CaseQueueComponent } from '../case-queue/case-queue.component';
import { caseRef, chipClass } from '../case-display';
import { KpiStripComponent } from '../kpi-strip/kpi-strip.component';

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
  readonly caseRef = caseRef;
  readonly chipClass = chipClass;

  ngOnInit(): void {
    this.service.load();
  }
}
