import { Component, Signal } from '@angular/core';
import { AuditService } from '../../services/audit.service';
import { InterventionLog } from '../../models/intervention.model';

@Component({
  selector: 'app-health-intervention-log',
  standalone: true,
  templateUrl: './health-intervention-log.component.html',
  styleUrls: ['./health-intervention-log.component.css']
})
export class HealthInterventionLogComponent {
  readonly logs: Signal<InterventionLog[]>;

  constructor(private auditService: AuditService) {
    this.logs = this.auditService.logs;
  }
}
