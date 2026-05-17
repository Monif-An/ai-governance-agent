import { Component, Signal, computed } from '@angular/core';
import { IncidentService } from '../../services/incident.service';
import { Incident } from '../../models/incident.model';

@Component({
  selector: 'app-health-alert-box',
  standalone: true,
  templateUrl: './health-alert-box.component.html',
  styleUrls: ['./health-alert-box.component.css']
})
export class HealthAlertBoxComponent {
  readonly blockedIncidents: Signal<Incident[]>;
  dismissed = false;

  constructor(private incidentService: IncidentService) {
    this.blockedIncidents = computed(() =>
      this.incidentService.incidents().filter(i => i.id.startsWith('HC-') && i.decision === 'Blocked')
    );
  }

  dismiss(): void {
    this.dismissed = true;
  }
}
