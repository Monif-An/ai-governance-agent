import { Component, OnInit } from '@angular/core';
import { ComplianceService } from '../../services/compliance.service';
import { ComplianceStatus } from '../../models/compliance.model';

@Component({
  selector: 'app-health-compliance-status',
  standalone: true,
  templateUrl: './health-compliance-status.component.html',
  styleUrls: ['./health-compliance-status.component.css']
})
export class HealthComplianceStatusComponent implements OnInit {
  compliance!: ComplianceStatus;

  constructor(private complianceService: ComplianceService) {}

  ngOnInit(): void {
    this.compliance = this.complianceService.getStatus();
  }
}
