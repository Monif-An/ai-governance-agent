import { ComponentFixture, TestBed } from '@angular/core/testing';
import { AuditLogComponent } from './audit-log.component';
import { AuditService } from '../../services/audit.service';
import { InterventionLog } from '../../models/intervention.model';
import { WritableSignal, signal } from '@angular/core';

const MOCK_LOGS: InterventionLog[] = [
  { action: 'Alert Issued',          supervisor: 'Dr. Sharma', time: '10:15 AM', domain: 'Healthcare' },
  { action: 'Intervention Approved', supervisor: 'Ms. Verma',  time: '10:18 AM', domain: 'Healthcare' },
  { action: 'Manual Override',       supervisor: 'Mr. Kumar',  time: '10:20 AM', domain: 'Education'  }
];

describe('AuditLogComponent', () => {
  let component: AuditLogComponent;
  let fixture: ComponentFixture<AuditLogComponent>;
  let logsSignal: WritableSignal<InterventionLog[]>;

  beforeEach(async () => {
    logsSignal = signal(MOCK_LOGS.map(l => ({ ...l })));

    await TestBed.configureTestingModule({
      imports: [AuditLogComponent],
      providers: [{ provide: AuditService, useValue: { logs: logsSignal } }]
    }).compileComponents();

    fixture = TestBed.createComponent(AuditLogComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });

  it('should say its data is a sample, not the agent', () => {
    const notice: HTMLElement = fixture.nativeElement.querySelector('.sample-notice');
    expect(notice.textContent).toContain('Sample data, not yet connected to the agent');
  });

  it('should split logs into 2 healthcare and 1 education entries', () => {
    expect(component.healthcareLogs().length).toBe(2);
    expect(component.educationLogs().length).toBe(1);
  });

  it('should render two section headers', () => {
    const headers = fixture.nativeElement.querySelectorAll('.section-header');
    expect(headers.length).toBe(2);
    expect(fixture.nativeElement.textContent).toContain('Healthcare');
    expect(fixture.nativeElement.textContent).toContain('Education');
  });

  it('should show healthcare log content', () => {
    expect(fixture.nativeElement.textContent).toContain('Alert Issued');
    expect(fixture.nativeElement.textContent).toContain('Dr. Sharma');
  });

  it('should collapse healthcare section when toggled', () => {
    component.toggleHealthcare();
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).not.toContain('Alert Issued');
  });

  it('should collapse education section when toggled', () => {
    component.toggleEducation();
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).not.toContain('Manual Override');
  });

  it('should update reactively when a new healthcare log is added', () => {
    logsSignal.update(current => [
      ...current,
      { action: 'Case Escalated', supervisor: 'Dr. Patel', time: '10:25 AM', domain: 'Healthcare' }
    ]);
    fixture.detectChanges();
    expect(component.healthcareLogs().length).toBe(3);
  });
});
