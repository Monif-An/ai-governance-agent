import { Component, OnInit } from '@angular/core';
import { ComplianceService } from '../../services/compliance.service';
import { ComplianceStatus } from '../../models/compliance.model';

@Component({
  selector: 'app-edu-compliance-status',
  standalone: true,
  templateUrl: './edu-compliance-status.component.html',
  styleUrl: './edu-compliance-status.component.css'
})
export class EduComplianceStatusComponent implements OnInit {
  compliance!: ComplianceStatus;

  constructor(private complianceService: ComplianceService) {}

  ngOnInit(): void {
    this.compliance = this.complianceService.getStatus();
  }
}
