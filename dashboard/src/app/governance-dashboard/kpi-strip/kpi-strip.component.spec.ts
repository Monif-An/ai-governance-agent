import { ComponentFixture, TestBed } from '@angular/core/testing';
import { KpiStripComponent } from './kpi-strip.component';
import { IncidentService } from '../../services/incident.service';
import { Incident } from '../../models/incident.model';
import { WritableSignal, signal } from '@angular/core';

const MOCK_INCIDENTS: Incident[] = [
  { id: 'ED-102', issue: 'Data Breach',  risk: 'High',     decision: 'NeedsReview', timestamp: 'Today' },
  { id: 'HC-210', issue: 'Misdiagnosis', risk: 'Critical', decision: 'Blocked',     timestamp: 'Yesterday' }
];

describe('KpiStripComponent', () => {
  let component: KpiStripComponent;
  let fixture: ComponentFixture<KpiStripComponent>;
  let incidentSignal: WritableSignal<Incident[]>;

  beforeEach(async () => {
    incidentSignal = signal([...MOCK_INCIDENTS]);

    await TestBed.configureTestingModule({
      imports: [KpiStripComponent],
      providers: [{ provide: IncidentService, useValue: { incidents: incidentSignal } }]
    }).compileComponents();

    fixture = TestBed.createComponent(KpiStripComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });

  it('should display total cases count', () => {
    const values = fixture.nativeElement.querySelectorAll('.kpi-value');
    expect(values[0].textContent?.trim()).toBe('2');
  });

  it('should display needs-review count', () => {
    const values = fixture.nativeElement.querySelectorAll('.kpi-value');
    expect(values[1].textContent?.trim()).toBe('1');
  });

  it('should display blocked count', () => {
    const values = fixture.nativeElement.querySelectorAll('.kpi-value');
    expect(values[2].textContent?.trim()).toBe('1');
  });

  it('should display compliance percentage with % sign', () => {
    const values = fixture.nativeElement.querySelectorAll('.kpi-value');
    expect(values[3].textContent?.trim()).toBe('0%');
  });

  it('should update KPI counts reactively when incident decision changes', () => {
    incidentSignal.update(list => list.map(i => i.id === 'HC-210' ? { ...i, decision: 'Safe' } : i));
    fixture.detectChanges();
    const values = fixture.nativeElement.querySelectorAll('.kpi-value');
    expect(values[2].textContent?.trim()).toBe('0');        // Blocked: 0
    expect(values[3].textContent?.trim()).toBe('50%');      // Compliance: 50%
  });
});
