export interface InterventionLog {
  action: string;
  supervisor: string;
  time: string;
  domain: 'Healthcare' | 'Education';
}
