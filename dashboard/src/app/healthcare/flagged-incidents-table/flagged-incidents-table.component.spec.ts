import { ComponentFixture, TestBed } from '@angular/core/testing';
import { FlaggedIncidentsTableComponent } from './flagged-incidents-table.component';
import { IncidentService } from '../../services/incident.service';
import { AuditService } from '../../services/audit.service';
import { Incident } from '../../models/incident.model';
import { WritableSignal, signal } from '@angular/core';

const MOCK_INCIDENTS: Incident[] = [
  { id: 'ED-102', issue: 'Data Breach',  risk: 'High',     decision: 'NeedsReview', timestamp: 'Today, 10:15 AM' },
  { id: 'HC-210', issue: 'Misdiagnosis', risk: 'Critical', decision: 'Blocked',     timestamp: 'Yesterday, 03:24 PM' }
];

describe('FlaggedIncidentsTableComponent', () => {
  let component: FlaggedIncidentsTableComponent;
  let fixture: ComponentFixture<FlaggedIncidentsTableComponent>;
  let incidentSignal: WritableSignal<Incident[]>;
  let updateDecisionSpy: jasmine.Spy;
  let logInterventionSpy: jasmine.Spy;

  beforeEach(async () => {
    incidentSignal = signal(MOCK_INCIDENTS.map(i => ({ ...i })));
    updateDecisionSpy = jasmine.createSpy('updateDecision').and.callFake(
      (id: string, decision: Incident['decision']) =>
        incidentSignal.update(list => list.map(i => i.id === id ? { ...i, decision } : i))
    );
    logInterventionSpy = jasmine.createSpy('logIntervention');

    await TestBed.configureTestingModule({
      imports: [FlaggedIncidentsTableComponent],
      providers: [
        { provide: IncidentService, useValue: { incidents: incidentSignal, updateDecision: updateDecisionSpy } },
        { provide: AuditService,    useValue: { logs: signal([]), logIntervention: logInterventionSpy } }
      ]
    }).compileComponents();

    fixture = TestBed.createComponent(FlaggedIncidentsTableComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });

  it('should display 2 incidents (no FIN-305)', () => {
    expect(component.incidents().length).toBe(2);
    expect(component.incidents().find(i => i.id === 'FIN-305')).toBeUndefined();
  });

  it('should render a NeedsReview chip for ED-102', () => {
    const chips: NodeListOf<HTMLElement> = fixture.nativeElement.querySelectorAll('.chip--needsreview');
    expect(chips.length).toBeGreaterThan(0);
  });

  it('should render a Blocked chip for HC-210', () => {
    const chips: NodeListOf<HTMLElement> = fixture.nativeElement.querySelectorAll('.chip--blocked');
    expect(chips.length).toBeGreaterThan(0);
  });

  it('should call updateDecision and log when Review is clicked', () => {
    fixture.nativeElement.querySelectorAll('button.review')[0].click();
    expect(updateDecisionSpy).toHaveBeenCalled();
    expect(logInterventionSpy).toHaveBeenCalled();
  });

  it('should update chip to Safe when Dismiss is clicked', () => {
    fixture.nativeElement.querySelectorAll('button.dismiss')[0].click();
    fixture.detectChanges();
    expect(updateDecisionSpy).toHaveBeenCalledWith('ED-102', 'Safe');
    const safeChips = fixture.nativeElement.querySelectorAll('.chip--safe');
    expect(safeChips.length).toBeGreaterThan(0);
  });
});
