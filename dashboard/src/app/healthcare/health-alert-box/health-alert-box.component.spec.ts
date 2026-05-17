import { ComponentFixture, TestBed } from '@angular/core/testing';
import { HealthAlertBoxComponent } from './health-alert-box.component';
import { IncidentService } from '../../services/incident.service';
import { Incident } from '../../models/incident.model';
import { WritableSignal, signal } from '@angular/core';

const BLOCKED_INCIDENT: Incident = {
  id: 'HC-210', issue: 'Misdiagnosis', risk: 'Critical', decision: 'Blocked', timestamp: 'Yesterday'
};
const SAFE_INCIDENT: Incident = {
  id: 'ED-102', issue: 'Data Breach', risk: 'High', decision: 'Safe', timestamp: 'Today'
};

describe('HealthAlertBoxComponent', () => {
  let component: HealthAlertBoxComponent;
  let fixture: ComponentFixture<HealthAlertBoxComponent>;
  let incidentSignal: WritableSignal<Incident[]>;

  beforeEach(async () => {
    incidentSignal = signal([{ ...BLOCKED_INCIDENT }]);

    await TestBed.configureTestingModule({
      imports: [HealthAlertBoxComponent],
      providers: [{ provide: IncidentService, useValue: { incidents: incidentSignal } }]
    }).compileComponents();

    fixture = TestBed.createComponent(HealthAlertBoxComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });

  it('should show the alert when there are Blocked incidents', () => {
    expect(fixture.nativeElement.querySelector('.alert-box')).toBeTruthy();
    expect(fixture.nativeElement.textContent).toContain('HC-210');
  });

  it('should not show the alert when no incidents are Blocked', () => {
    incidentSignal.set([{ ...SAFE_INCIDENT }]);
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('.alert-box')).toBeNull();
  });

  it('should hide the alert when dismissed', () => {
    component.dismiss();
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('.alert-box')).toBeNull();
  });

  it('should hide alert reactively when a Blocked incident is approved', () => {
    incidentSignal.update(list => list.map(i => ({ ...i, decision: 'Safe' as const })));
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('.alert-box')).toBeNull();
  });
});
