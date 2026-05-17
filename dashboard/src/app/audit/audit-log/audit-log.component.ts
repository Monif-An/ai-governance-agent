import { Component, Signal, computed } from '@angular/core';
import { AuditService } from '../../services/audit.service';
import { InterventionLog } from '../../models/intervention.model';

@Component({
  selector: 'app-audit-log',
  standalone: true,
  templateUrl: './audit-log.component.html',
  styleUrls: ['./audit-log.component.css']
})
export class AuditLogComponent {
  readonly healthcareLogs: Signal<InterventionLog[]>;
  readonly educationLogs: Signal<InterventionLog[]>;

  healthcareExpanded = true;
  educationExpanded = true;

  constructor(private auditService: AuditService) {
    this.healthcareLogs = computed(() =>
      this.auditService.logs().filter(l => l.domain === 'Healthcare')
    );
    this.educationLogs = computed(() =>
      this.auditService.logs().filter(l => l.domain === 'Education')
    );
  }

  toggleHealthcare(): void { this.healthcareExpanded = !this.healthcareExpanded; }
  toggleEducation(): void  { this.educationExpanded  = !this.educationExpanded;  }
}
