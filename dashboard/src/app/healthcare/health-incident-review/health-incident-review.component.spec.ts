import { ComponentFixture, TestBed } from '@angular/core/testing';
import { HealthIncidentReviewComponent } from './health-incident-review.component';
import { IncidentService } from '../../services/incident.service';
import { DashboardService } from '../../services/dashboard.service';
import { AuditService } from '../../services/audit.service';
import { Incident } from '../../models/incident.model';
import { Explanation } from '../../models/explanation.model';
import { WritableSignal, signal } from '@angular/core';

const MOCK_INCIDENT: Incident = {
  id: 'HC-210', issue: 'Misdiagnosis', risk: 'Critical', decision: 'Blocked', timestamp: 'Yesterday, 03:24 PM'
};

const MOCK_EXPLANATION: Explanation = {
  framework: 'NIST AI RMF', articleAnchor: 'GV-1.2', ruleCategory: 'Human Oversight',
  rationale: 'AI diagnostic model produced a high-confidence misdiagnosis without human review.',
  recommendedAction: 'Escalate to senior clinician before any treatment decision.'
};

describe('HealthIncidentReviewComponent', () => {
  let component: HealthIncidentReviewComponent;
  let fixture: ComponentFixture<HealthIncidentReviewComponent>;
  let incidentSignal: WritableSignal<Incident[]>;
  let updateDecisionSpy: jasmine.Spy;
  let logInterventionSpy: jasmine.Spy;

  beforeEach(async () => {
    incidentSignal = signal([{ ...MOCK_INCIDENT }]);
    updateDecisionSpy = jasmine.createSpy('updateDecision').and.callFake(
      (id: string, decision: Incident['decision']) =>
        incidentSignal.update(list => list.map(i => i.id === id ? { ...i, decision } : i))
    );
    logInterventionSpy = jasmine.createSpy('logIntervention');

    await TestBed.configureTestingModule({
      imports: [HealthIncidentReviewComponent],
      providers: [
        { provide: IncidentService, useValue: {
            incidents: incidentSignal,
            getById: (id: string) => incidentSignal().find(i => i.id === id),
            updateDecision: updateDecisionSpy
          }
        },
        { provide: DashboardService,  useValue: { getExplanation: () => MOCK_EXPLANATION } },
        { provide: AuditService,      useValue: { logs: signal([]), logIntervention: logInterventionSpy } }
      ]
    }).compileComponents();

    fixture = TestBed.createComponent(HealthIncidentReviewComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });

  it('should expose HC-210 via the incident signal', () => {
    expect(component.incident()?.id).toBe('HC-210');
  });

  it('should render a Blocked decision chip', () => {
    const chip: HTMLElement = fixture.nativeElement.querySelector('.chip--blocked');
    expect(chip).toBeTruthy();
    expect(chip.textContent?.trim()).toBe('Blocked');
  });

  it('should render the explanation panel', () => {
    expect(fixture.nativeElement.querySelector('app-health-explanation-panel')).toBeTruthy();
    expect(fixture.nativeElement.textContent).toContain('NIST AI RMF');
  });

  it('should set decision to Safe and log when Approve is clicked', () => {
    fixture.nativeElement.querySelector('button.approve').click();
    fixture.detectChanges();
    expect(updateDecisionSpy).toHaveBeenCalledWith('HC-210', 'Safe');
    expect(logInterventionSpy).toHaveBeenCalled();
    expect(fixture.nativeElement.querySelector('.chip--safe')).toBeTruthy();
  });

  it('should set decision to NeedsReview and log when Override is clicked', () => {
    fixture.nativeElement.querySelector('button.override').click();
    fixture.detectChanges();
    expect(updateDecisionSpy).toHaveBeenCalledWith('HC-210', 'NeedsReview');
    expect(logInterventionSpy).toHaveBeenCalled();
  });
});
