import { Component, Signal, computed } from '@angular/core';
import { DashboardService } from '../../services/dashboard.service';
import { IncidentService } from '../../services/incident.service';
import { AuditService } from '../../services/audit.service';
import { Incident } from '../../models/incident.model';
import { Explanation } from '../../models/explanation.model';
import { HealthExplanationPanelComponent } from '../health-explanation-panel/health-explanation-panel.component';

@Component({
  selector: 'app-health-incident-review',
  standalone: true,
  imports: [HealthExplanationPanelComponent],
  templateUrl: './health-incident-review.component.html',
  styleUrls: ['./health-incident-review.component.css']
})
export class HealthIncidentReviewComponent {
  readonly incident: Signal<Incident | undefined>;
  readonly explanation: Explanation | undefined;

  constructor(
    private incidentService: IncidentService,
    private dashboardService: DashboardService,
    private auditService: AuditService
  ) {
    this.incident = computed(() => this.incidentService.getById('HC-210'));
    this.explanation = this.dashboardService.getExplanation('HC-210');
  }

  onApprove(): void {
    const inc = this.incident();
    if (!inc) return;
    this.incidentService.updateDecision(inc.id, 'Safe');
    this.auditService.logIntervention(`Approved: ${inc.id}`, 'Supervisor', 'Healthcare');
  }

  onOverride(): void {
    const inc = this.incident();
    if (!inc) return;
    this.incidentService.updateDecision(inc.id, 'NeedsReview');
    this.auditService.logIntervention(`Override requested: ${inc.id}`, 'Supervisor', 'Healthcare');
  }
}
