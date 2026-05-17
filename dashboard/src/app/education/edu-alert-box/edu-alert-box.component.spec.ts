import { ComponentFixture, TestBed } from '@angular/core/testing';
import { EduAlertBoxComponent } from './edu-alert-box.component';
import { IncidentService } from '../../services/incident.service';
import { Incident } from '../../models/incident.model';
import { WritableSignal, signal } from '@angular/core';

const BLOCKED_EDU: Incident = {
  id: 'ED-102', issue: 'Data Breach', risk: 'High', decision: 'Blocked', timestamp: 'Today'
};
const SAFE_EDU: Incident = {
  id: 'ED-102', issue: 'Data Breach', risk: 'High', decision: 'Safe', timestamp: 'Today'
};
const BLOCKED_HC: Incident = {
  id: 'HC-210', issue: 'Misdiagnosis', risk: 'Critical', decision: 'Blocked', timestamp: 'Yesterday'
};

describe('EduAlertBoxComponent', () => {
  let component: EduAlertBoxComponent;
  let fixture: ComponentFixture<EduAlertBoxComponent>;
  let incidentSignal: WritableSignal<Incident[]>;

  beforeEach(async () => {
    incidentSignal = signal([{ ...BLOCKED_EDU }]);

    await TestBed.configureTestingModule({
      imports: [EduAlertBoxComponent],
      providers: [{ provide: IncidentService, useValue: { incidents: incidentSignal } }]
    }).compileComponents();

    fixture = TestBed.createComponent(EduAlertBoxComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });

  it('should show the alert when there are Blocked ED-* incidents', () => {
    expect(fixture.nativeElement.querySelector('.alert-box')).toBeTruthy();
    expect(fixture.nativeElement.textContent).toContain('ED-102');
  });

  it('should not show the alert when no ED-* incidents are Blocked', () => {
    incidentSignal.set([{ ...SAFE_EDU }]);
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('.alert-box')).toBeNull();
  });

  it('should hide the alert when dismissed', () => {
    component.dismiss();
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('.alert-box')).toBeNull();
  });

  it('should not show alert for Blocked HC-* incidents', () => {
    incidentSignal.set([{ ...BLOCKED_HC }]);
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('.alert-box')).toBeNull();
  });
});
