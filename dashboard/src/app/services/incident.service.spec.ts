import { TestBed } from '@angular/core/testing';
import { IncidentService } from './incident.service';

describe('IncidentService', () => {
  let service: IncidentService;

  beforeEach(() => {
    TestBed.configureTestingModule({});
    service = TestBed.inject(IncidentService);
  });

  it('should be created', () => {
    expect(service).toBeTruthy();
  });

  it('should return 2 incidents from getAll()', () => {
    expect(service.getAll().length).toBe(2);
  });

  it('should find HC-210 via getById()', () => {
    const incident = service.getById('HC-210');
    expect(incident).toBeDefined();
    expect(incident?.issue).toBe('Misdiagnosis');
    expect(incident?.decision).toBe('Blocked');
  });

  it('should return undefined for an unknown id', () => {
    expect(service.getById('FIN-305')).toBeUndefined();
  });

  it('should update decision reactively via updateDecision()', () => {
    service.updateDecision('HC-210', 'Safe');
    expect(service.getById('HC-210')?.decision).toBe('Safe');
    expect(service.incidents().find(i => i.id === 'HC-210')?.decision).toBe('Safe');
  });

  it('should not mutate other incidents when updating one', () => {
    service.updateDecision('HC-210', 'Safe');
    expect(service.getById('ED-102')?.decision).toBe('Blocked');
  });
});
