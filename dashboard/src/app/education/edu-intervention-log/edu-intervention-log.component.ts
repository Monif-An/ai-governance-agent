import { Component, Signal } from '@angular/core';
import { AuditService } from '../../services/audit.service';
import { InterventionLog } from '../../models/intervention.model';

@Component({
  selector: 'app-edu-intervention-log',
  standalone: true,
  templateUrl: './edu-intervention-log.component.html',
  styleUrl: './edu-intervention-log.component.css'
})
export class EduInterventionLogComponent {
  readonly logs: Signal<InterventionLog[]>;

  constructor(private auditService: AuditService) {
    this.logs = this.auditService.logs;
  }
}
