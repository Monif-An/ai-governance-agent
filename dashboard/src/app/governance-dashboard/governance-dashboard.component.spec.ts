import { ComponentFixture, TestBed } from '@angular/core/testing';

import { GovernanceDashboardComponent } from './governance-dashboard.component';

describe('GovernanceDashboardComponent', () => {
  let component: GovernanceDashboardComponent;
  let fixture: ComponentFixture<GovernanceDashboardComponent>;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [GovernanceDashboardComponent]
    })
    .compileComponents();

    fixture = TestBed.createComponent(GovernanceDashboardComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
