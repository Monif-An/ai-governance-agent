import { Component, Signal, computed } from '@angular/core';
import { IncidentService } from '../../services/incident.service';
import { Incident } from '../../models/incident.model';

@Component({
  selector: 'app-edu-alert-box',
  standalone: true,
  templateUrl: './edu-alert-box.component.html',
  styleUrl: './edu-alert-box.component.css'
})
export class EduAlertBoxComponent {
  readonly blockedIncidents: Signal<Incident[]>;
  dismissed = false;

  constructor(private incidentService: IncidentService) {
    this.blockedIncidents = computed(() =>
      this.incidentService.incidents().filter(i => i.id.startsWith('ED-') && i.decision === 'Blocked')
    );
  }

  dismiss(): void {
    this.dismissed = true;
  }
}
