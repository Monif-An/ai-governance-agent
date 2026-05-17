import { Component, Signal, computed } from '@angular/core';
import { IncidentService } from '../../services/incident.service';
import { DashboardMetrics } from '../../models/dashboard-metrics.model';

@Component({
  selector: 'app-kpi-strip',
  standalone: true,
  templateUrl: './kpi-strip.component.html',
  styleUrls: ['./kpi-strip.component.css']
})
export class KpiStripComponent {
  readonly metrics: Signal<DashboardMetrics>;

  constructor(private incidentService: IncidentService) {
    this.metrics = computed(() => {
      const incidents  = this.incidentService.incidents();
      const total      = incidents.length;
      const needsReview = incidents.filter(i => i.decision === 'NeedsReview').length;
      const blocked    = incidents.filter(i => i.decision === 'Blocked').length;
      const safe       = incidents.filter(i => i.decision === 'Safe').length;
      const compliancePct = total > 0 ? Math.round((safe / total) * 100) : 100;
      return { totalCases: total, needsReviewCount: needsReview, blockedCount: blocked, compliancePct };
    });
  }
}
