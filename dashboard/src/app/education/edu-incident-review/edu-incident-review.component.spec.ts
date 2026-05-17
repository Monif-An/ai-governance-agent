import { ComponentFixture, TestBed } from '@angular/core/testing';
import { EduIncidentReviewComponent } from './edu-incident-review.component';
import { IncidentService } from '../../services/incident.service';
import { DashboardService } from '../../services/dashboard.service';
import { AuditService } from '../../services/audit.service';
import { Incident } from '../../models/incident.model';
import { Explanation } from '../../models/explanation.model';
import { WritableSignal, signal } from '@angular/core';

const MOCK_INCIDENT: Incident = {
  id: 'ED-102', issue: 'Data Breach', risk: 'High', decision: 'NeedsReview', timestamp: 'Today, 10:15 AM'
};

const MOCK_EXPLANATION: Explanation = {
  framework: 'EU AI Act',
  articleAnchor: 'Article 13',
  ruleCategory: 'Transparency',
  rationale: 'Student performance data was transmitted to a third-party analytics provider without consent.',
  recommendedAction: 'Suspend data transfer immediately and notify the Data Protection Officer.'
};

describe('EduIncidentReviewComponent', () => {
  let component: EduIncidentReviewComponent;
  let fixture: ComponentFixture<EduIncidentReviewComponent>;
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
      imports: [EduIncidentReviewComponent],
      providers: [
        { provide: IncidentService, useValue: {
            incidents: incidentSignal,
            getById: (id: string) => incidentSignal().find(i => i.id === id),
            updateDecision: updateDecisionSpy
          }
        },
        { provide: DashboardService, useValue: { getExplanation: () => MOCK_EXPLANATION } },
        { provide: AuditService,     useValue: { logs: signal([]), logIntervention: logInterventionSpy } }
      ]
    }).compileComponents();

    fixture = TestBed.createComponent(EduIncidentReviewComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });

  it('should expose ED-102 via the incident signal', () => {
    expect(component.incident()?.id).toBe('ED-102');
  });

  it('should render a NeedsReview decision chip', () => {
    const chip: HTMLElement = fixture.nativeElement.querySelector('.chip--needsreview');
    expect(chip).toBeTruthy();
    expect(chip.textContent?.trim()).toBe('NeedsReview');
  });

  it('should render the explanation panel', () => {
    expect(fixture.nativeElement.querySelector('app-health-explanation-panel')).toBeTruthy();
    expect(fixture.nativeElement.textContent).toContain('EU AI Act');
  });

  it('should set decision to Safe and log when Approve is clicked', () => {
    fixture.nativeElement.querySelector('button.approve').click();
    fixture.detectChanges();
    expect(updateDecisionSpy).toHaveBeenCalledWith('ED-102', 'Safe');
    expect(logInterventionSpy).toHaveBeenCalled();
    expect(fixture.nativeElement.querySelector('.chip--safe')).toBeTruthy();
  });

  it('should set decision to NeedsReview and log when Override is clicked', () => {
    incidentSignal.update(list => list.map(i => ({ ...i, decision: 'Blocked' as const })));
    fixture.detectChanges();
    fixture.nativeElement.querySelector('button.override').click();
    fixture.detectChanges();
    expect(updateDecisionSpy).toHaveBeenCalledWith('ED-102', 'NeedsReview');
    expect(logInterventionSpy).toHaveBeenCalled();
  });
});
