import { Component } from '@angular/core';
import { HealthAlertBoxComponent } from '../healthcare/health-alert-box/health-alert-box.component';
import { HealthComplianceStatusComponent } from '../healthcare/health-compliance-status/health-compliance-status.component';
import { HealthIncidentReviewComponent } from '../healthcare/health-incident-review/health-incident-review.component';
import { HealthInterventionLogComponent } from '../healthcare/health-intervention-log/health-intervention-log.component';
import { FlaggedIncidentsTableComponent } from '../healthcare/flagged-incidents-table/flagged-incidents-table.component';
import { KpiStripComponent } from './kpi-strip/kpi-strip.component';

@Component({
  selector: 'app-governance-dashboard',
  standalone: true,
  imports: [
    KpiStripComponent,
    HealthAlertBoxComponent,
    HealthComplianceStatusComponent,
    HealthIncidentReviewComponent,
    HealthInterventionLogComponent,
    FlaggedIncidentsTableComponent
  ],
  templateUrl: './governance-dashboard.component.html',
  styleUrls: ['./governance-dashboard.component.css']
})
export class GovernanceDashboardComponent {}
