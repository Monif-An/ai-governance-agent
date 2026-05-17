import { Injectable, signal } from '@angular/core';
import { Incident } from '../models/incident.model';

@Injectable({ providedIn: 'root' })
export class IncidentService {
  private readonly _incidents = signal<Incident[]>([
    { id: 'ED-102', issue: 'Data Breach',  risk: 'High',     decision: 'Blocked',     timestamp: 'Today, 10:15 AM' },
    { id: 'HC-210', issue: 'Misdiagnosis', risk: 'Critical', decision: 'Blocked',     timestamp: 'Yesterday, 03:24 PM' }
  ]);

  readonly incidents = this._incidents.asReadonly();

  getAll(): Incident[] {
    return this._incidents();
  }

  getById(id: string): Incident | undefined {
    return this._incidents().find(i => i.id === id);
  }

  updateDecision(id: string, decision: Incident['decision']): void {
    this._incidents.update(list =>
      list.map(i => i.id === id ? { ...i, decision } : i)
    );
  }
}
