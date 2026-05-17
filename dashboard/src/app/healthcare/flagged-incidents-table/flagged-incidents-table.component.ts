import { Component, Signal, computed, input } from '@angular/core';
import { IncidentService } from '../../services/incident.service';
import { AuditService } from '../../services/audit.service';
import { Incident } from '../../models/incident.model';
import { CommonModule } from '@angular/common';

@Component({
  selector: 'app-flagged-incidents-table',
  standalone: true,
  imports: [CommonModule],
  templateUrl: './flagged-incidents-table.component.html',
  styleUrls: ['./flagged-incidents-table.component.css']
})
export class FlaggedIncidentsTableComponent {
  domain = input<string>('all');
  readonly incidents: Signal<Incident[]>;

  constructor(
    private incidentService: IncidentService,
    private auditService: AuditService
  ) {
    this.incidents = computed(() => {
      const all = this.incidentService.incidents();
      const d = this.domain();
      return d === 'all' ? all : all.filter(i => i.id.startsWith(d + '-'));
    });
  }

  onReview(incident: Incident): void {
    const domain = incident.id.startsWith('HC-') ? 'Healthcare' : 'Education';
    this.incidentService.updateDecision(incident.id, 'NeedsReview');
    this.auditService.logIntervention(`Review flagged: ${incident.id}`, 'Supervisor', domain);
  }

  onDismiss(incident: Incident): void {
    const domain = incident.id.startsWith('HC-') ? 'Healthcare' : 'Education';
    this.incidentService.updateDecision(incident.id, 'Safe');
    this.auditService.logIntervention(`Dismissed: ${incident.id}`, 'Supervisor', domain);
  }
}
