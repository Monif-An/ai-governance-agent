import { TestBed } from '@angular/core/testing';
import { AuditService } from './audit.service';

describe('AuditService', () => {
  let service: AuditService;

  beforeEach(() => {
    TestBed.configureTestingModule({});
    service = TestBed.inject(AuditService);
  });

  it('should be created', () => {
    expect(service).toBeTruthy();
  });

  it('should start with three pre-seeded intervention logs', () => {
    expect(service.logs().length).toBe(3);
  });

  it('should append a new entry via logIntervention()', () => {
    service.logIntervention('Case Approved', 'Dr. Test', 'Healthcare');
    expect(service.logs().length).toBe(4);
    expect(service.logs()[3].action).toBe('Case Approved');
    expect(service.logs()[3].supervisor).toBe('Dr. Test');
    expect(service.logs()[3].domain).toBe('Healthcare');
  });

  it('should not mutate previous log entries when appending', () => {
    const before = service.logs()[0].action;
    service.logIntervention('New Action', 'Dr. Test', 'Education');
    expect(service.logs()[0].action).toBe(before);
  });
});
