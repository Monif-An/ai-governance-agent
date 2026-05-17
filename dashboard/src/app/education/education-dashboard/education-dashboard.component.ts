import { Component } from '@angular/core';
import { EduAlertBoxComponent } from '../edu-alert-box/edu-alert-box.component';
import { EduComplianceStatusComponent } from '../edu-compliance-status/edu-compliance-status.component';
import { EduIncidentReviewComponent } from '../edu-incident-review/edu-incident-review.component';
import { EduInterventionLogComponent } from '../edu-intervention-log/edu-intervention-log.component';
import { KpiStripComponent } from '../../governance-dashboard/kpi-strip/kpi-strip.component';
import { FlaggedIncidentsTableComponent } from '../../healthcare/flagged-incidents-table/flagged-incidents-table.component';

@Component({
  selector: 'app-education-dashboard',
  standalone: true,
  imports: [
    KpiStripComponent,
    EduAlertBoxComponent,
    EduComplianceStatusComponent,
    EduIncidentReviewComponent,
    EduInterventionLogComponent,
    FlaggedIncidentsTableComponent
  ],
  templateUrl: './education-dashboard.component.html',
  styleUrls: ['./education-dashboard.component.css']
})
export class EducationDashboardComponent {}
