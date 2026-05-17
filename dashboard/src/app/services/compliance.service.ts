import { Injectable } from '@angular/core';
import { ComplianceStatus } from '../models/compliance.model';

@Injectable({ providedIn: 'root' })
export class ComplianceService {
  getStatus(): ComplianceStatus {
    return {
      status: 'Compliant',
      activeCases: 5,
      policies: ['EU AI Act', 'NIST AI RMF', 'India AI Sutras', 'China AI Regulations']
    };
  }
}
