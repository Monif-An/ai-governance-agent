import { ComponentFixture, TestBed } from '@angular/core/testing';
import { EduInterventionLogComponent } from './edu-intervention-log.component';
import { AuditService } from '../../services/audit.service';
import { InterventionLog } from '../../models/intervention.model';
import { WritableSignal, signal } from '@angular/core';

const MOCK_LOGS: InterventionLog[] = [
  { action: 'Alert Issued', supervisor: 'Ms. Verma', time: '10:15 AM', domain: 'Education' }
];

describe('EduInterventionLogComponent', () => {
  let component: EduInterventionLogComponent;
  let fixture: ComponentFixture<EduInterventionLogComponent>;
  let logsSignal: WritableSignal<InterventionLog[]>;

  beforeEach(async () => {
    logsSignal = signal(MOCK_LOGS.map(l => ({ ...l })));

    await TestBed.configureTestingModule({
      imports: [EduInterventionLogComponent],
      providers: [{ provide: AuditService, useValue: { logs: logsSignal } }]
    }).compileComponents();

    fixture = TestBed.createComponent(EduInterventionLogComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });

  it('should display initial log entries', () => {
    const rows = fixture.nativeElement.querySelectorAll('tr');
    expect(rows.length).toBe(2); // header + 1 data row
  });

  it('should reflect new entries added to the signal', () => {
    logsSignal.update(current => [
      ...current,
      { action: 'Manual Override', supervisor: 'Mr. Kumar', time: '10:20 AM', domain: 'Education' }
    ]);
    fixture.detectChanges();
    const rows = fixture.nativeElement.querySelectorAll('tr');
    expect(rows.length).toBe(3); // header + 2 data rows
  });
});
