import { Injectable } from '@angular/core';
import { IncidentService } from './incident.service';
import { ComplianceService } from './compliance.service';
import { Incident } from '../models/incident.model';
import { Explanation } from '../models/explanation.model';
import { DashboardMetrics } from '../models/dashboard-metrics.model';
import { ComplianceStatus } from '../models/compliance.model';
import { InterventionLog } from '../models/intervention.model';

@Injectable({ providedIn: 'root' })
export class DashboardService {

  constructor(
    private incidentService: IncidentService,
    private complianceService: ComplianceService
  ) {}

  getComplianceStatus(): ComplianceStatus {
    return this.complianceService.getStatus();
  }

  getIncidents(): Incident[] {
    return this.incidentService.getAll();
  }

  getMetrics(): DashboardMetrics {
    const incidents = this.incidentService.getAll();
    const total       = incidents.length;
    const needsReview = incidents.filter(i => i.decision === 'NeedsReview').length;
    const blocked     = incidents.filter(i => i.decision === 'Blocked').length;
    const safe        = incidents.filter(i => i.decision === 'Safe').length;
    const compliancePct = total > 0 ? Math.round((safe / total) * 100) : 100;
    return { totalCases: total, needsReviewCount: needsReview, blockedCount: blocked, compliancePct };
  }

  getExplanation(incidentId: string): Explanation | undefined {
    const explanations: Record<string, Explanation> = {
      'HC-210': {
        framework: 'NIST AI RMF',
        articleAnchor: 'GV-1.2',
        ruleCategory: 'Human Oversight',
        rationale: 'AI diagnostic model produced a high-confidence misdiagnosis without mandatory human review, violating the human-in-the-loop requirement for high-risk medical decisions.',
        recommendedAction: 'Escalate to senior clinician before any treatment decision. Document override rationale for audit trail.'
      },
      'ED-102': {
        framework: 'EU AI Act',
        articleAnchor: 'Article 13',
        ruleCategory: 'Transparency',
        rationale: 'Student performance data was transmitted to a third-party analytics provider without explicit consent or disclosure, breaching transparency obligations for high-risk AI in education.',
        recommendedAction: 'Suspend data transfer immediately and notify the Data Protection Officer. Obtain informed consent before resuming.'
      }
    };
    return explanations[incidentId];
  }

  getInterventionLogs(): InterventionLog[] {
    return [
      { action: 'Alert Issued',          supervisor: 'Dr. Sharma', time: '10:15 AM', domain: 'Healthcare' },
      { action: 'Intervention Approved', supervisor: 'Ms. Verma',  time: '10:18 AM', domain: 'Healthcare' },
      { action: 'Manual Override',       supervisor: 'Mr. Kumar',  time: '10:20 AM', domain: 'Education'  }
    ];
  }
}
