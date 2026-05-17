import { TestBed } from '@angular/core/testing';

import { ComplianceService } from './compliance.service';

describe('ComplianceService', () => {
  let service: ComplianceService;

  beforeEach(() => {
    TestBed.configureTestingModule({});
    service = TestBed.inject(ComplianceService);
  });

  it('should be created', () => {
    expect(service).toBeTruthy();
  });

  it('should return Compliant status', () => {
    expect(service.getStatus().status).toBe('Compliant');
  });

  it('should list all 4 governance frameworks', () => {
    const policies = service.getStatus().policies;
    expect(policies.length).toBe(4);
    expect(policies).toContain('EU AI Act');
    expect(policies).toContain('NIST AI RMF');
    expect(policies).toContain('India AI Sutras');
    expect(policies).toContain('China AI Regulations');
  });
});
