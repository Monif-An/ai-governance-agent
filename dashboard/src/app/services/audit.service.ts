import { Injectable, signal } from '@angular/core';
import { InterventionLog } from '../models/intervention.model';

@Injectable({ providedIn: 'root' })
export class AuditService {
  private readonly _logs = signal<InterventionLog[]>([
    { action: 'Alert Issued',          supervisor: 'Dr. Sharma', time: '10:15 AM', domain: 'Healthcare' },
    { action: 'Intervention Approved', supervisor: 'Ms. Verma',  time: '10:18 AM', domain: 'Healthcare' },
    { action: 'Manual Override',       supervisor: 'Mr. Kumar',  time: '10:20 AM', domain: 'Education'  }
  ]);

  readonly logs = this._logs.asReadonly();

  logIntervention(action: string, supervisor: string, domain: 'Healthcare' | 'Education'): void {
    const time = new Date().toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit' });
    this._logs.update(current => [...current, { action, supervisor, time, domain }]);
  }
}
