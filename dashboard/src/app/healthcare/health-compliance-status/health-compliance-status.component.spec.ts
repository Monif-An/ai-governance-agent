import { ComponentFixture, TestBed } from '@angular/core/testing';
import { HealthComplianceStatusComponent } from './health-compliance-status.component';
import { ComplianceService } from '../../services/compliance.service';
import { ComplianceStatus } from '../../models/compliance.model';

const MOCK_COMPLIANCE: ComplianceStatus = {
  status: 'Compliant',
  activeCases: 5,
  policies: ['EU AI Act', 'NIST AI RMF', 'India AI Sutras', 'China AI Regulations']
};

const mockComplianceService = {
  getStatus: () => MOCK_COMPLIANCE
};

describe('HealthComplianceStatusComponent', () => {
  let component: HealthComplianceStatusComponent;
  let fixture: ComponentFixture<HealthComplianceStatusComponent>;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [HealthComplianceStatusComponent],
      providers: [{ provide: ComplianceService, useValue: mockComplianceService }]
    }).compileComponents();

    fixture = TestBed.createComponent(HealthComplianceStatusComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });

  it('should display Compliant status', () => {
    const statusText: HTMLElement = fixture.nativeElement.querySelector('.status-text');
    expect(statusText.textContent?.trim()).toBe('Compliant');
  });

  it('should list all 4 governance frameworks in the policy list', () => {
    const items: NodeListOf<HTMLElement> = fixture.nativeElement.querySelectorAll('li');
    expect(items.length).toBe(4);
    const text = Array.from(items).map(li => li.textContent?.trim());
    expect(text).toContain('EU AI Act');
    expect(text).toContain('NIST AI RMF');
    expect(text).toContain('India AI Sutras');
    expect(text).toContain('China AI Regulations');
  });
});
