import { ComponentFixture, TestBed } from '@angular/core/testing';
import { HealthExplanationPanelComponent } from './health-explanation-panel.component';
import { Explanation } from '../../models/explanation.model';

const MOCK_EXPLANATION: Explanation = {
  framework: 'NIST AI RMF',
  articleAnchor: 'GV-1.2',
  ruleCategory: 'Human Oversight',
  rationale: 'AI diagnostic model produced a high-confidence misdiagnosis without human review.',
  recommendedAction: 'Escalate to senior clinician before any treatment decision.'
};

describe('HealthExplanationPanelComponent', () => {
  let component: HealthExplanationPanelComponent;
  let fixture: ComponentFixture<HealthExplanationPanelComponent>;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [HealthExplanationPanelComponent]
    }).compileComponents();

    fixture = TestBed.createComponent(HealthExplanationPanelComponent);
    component = fixture.componentInstance;
    component.explanation = MOCK_EXPLANATION;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });

  it('should display all five explanation fields', () => {
    const el: HTMLElement = fixture.nativeElement;
    const dds = el.querySelectorAll('dd');
    expect(dds.length).toBe(5);
    expect(dds[0].textContent?.trim()).toBe('NIST AI RMF');
    expect(dds[1].textContent?.trim()).toBe('GV-1.2');
    expect(dds[2].textContent?.trim()).toBe('Human Oversight');
    expect(dds[3].textContent?.trim()).toContain('misdiagnosis');
    expect(dds[4].textContent?.trim()).toContain('clinician');
  });

  it('should show the framework name in the rendered output', () => {
    const el: HTMLElement = fixture.nativeElement;
    expect(el.textContent).toContain('NIST AI RMF');
  });
});
