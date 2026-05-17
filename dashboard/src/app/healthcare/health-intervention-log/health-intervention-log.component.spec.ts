import { ComponentFixture, TestBed } from '@angular/core/testing';
import { HealthInterventionLogComponent } from './health-intervention-log.component';
import { AuditService } from '../../services/audit.service';
import { InterventionLog } from '../../models/intervention.model';
import { WritableSignal, signal } from '@angular/core';

const INITIAL_LOGS: InterventionLog[] = [
  { action: 'Alert Issued', supervisor: 'Dr. Sharma', time: '10:15 AM', domain: 'Healthcare' }
];

describe('HealthInterventionLogComponent', () => {
  let component: HealthInterventionLogComponent;
  let fixture: ComponentFixture<HealthInterventionLogComponent>;
  let mockLogs: WritableSignal<InterventionLog[]>;

  beforeEach(async () => {
    // Fresh signal per test — avoids cross-test state leakage when order is random
    mockLogs = signal([...INITIAL_LOGS]);

    await TestBed.configureTestingModule({
      imports: [HealthInterventionLogComponent],
      providers: [{ provide: AuditService, useValue: { logs: mockLogs } }]
    }).compileComponents();

    fixture = TestBed.createComponent(HealthInterventionLogComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });

  it('should display initial logs from AuditService', () => {
    const rows = fixture.nativeElement.querySelectorAll('tr');
    expect(rows.length).toBe(2); // 1 header + 1 data row
    expect(rows[1].textContent).toContain('Alert Issued');
  });

  it('should reflect new entries appended to the signal', () => {
    mockLogs.update(l => [...l, { action: 'Case Approved', supervisor: 'Ms. Verma', time: '11:00 AM', domain: 'Healthcare' }]);
    fixture.detectChanges();
    const rows = fixture.nativeElement.querySelectorAll('tr');
    expect(rows.length).toBe(3); // 1 header + 2 data rows
    expect(fixture.nativeElement.textContent).toContain('Case Approved');
  });
});
