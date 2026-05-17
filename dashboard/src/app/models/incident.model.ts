export interface Incident {
  id: string;
  issue: string;
  risk: 'High' | 'Critical' | 'Medium' | 'Low';
  decision: 'Safe' | 'NeedsReview' | 'Blocked';
  timestamp: string;
}
