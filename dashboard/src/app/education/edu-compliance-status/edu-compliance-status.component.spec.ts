import { ComponentFixture, TestBed } from '@angular/core/testing';
import { EduComplianceStatusComponent } from './edu-compliance-status.component';
import { ComplianceService } from '../../services/compliance.service';

const MOCK_COMPLIANCE = {
  status: 'Compliant',
  activeCases: 5,
  policies: ['EU AI Act', 'NIST AI RMF', 'India AI Sutras', 'China AI Regulations']
};

describe('EduComplianceStatusComponent', () => {
  let component: EduComplianceStatusComponent;
  let fixture: ComponentFixture<EduComplianceStatusComponent>;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [EduComplianceStatusComponent],
      providers: [{ provide: ComplianceService, useValue: { getStatus: () => MOCK_COMPLIANCE } }]
    }).compileComponents();

    fixture = TestBed.createComponent(EduComplianceStatusComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });

  it('should display Compliant status', () => {
    expect(fixture.nativeElement.textContent).toContain('Compliant');
  });

  it('should list all 4 governance frameworks', () => {
    const items: NodeListOf<HTMLElement> = fixture.nativeElement.querySelectorAll('li');
    expect(items.length).toBe(4);
    const texts = Array.from(items).map((li: HTMLElement) => li.textContent?.trim());
    expect(texts).toContain('EU AI Act');
    expect(texts).toContain('NIST AI RMF');
    expect(texts).toContain('India AI Sutras');
    expect(texts).toContain('China AI Regulations');
  });
});
