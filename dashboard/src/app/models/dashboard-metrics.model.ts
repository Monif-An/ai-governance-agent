export interface DashboardMetrics {
  totalCases: number;
  needsReviewCount: number;
  blockedCount: number;
  compliancePct: number;  // percentage of incidents classified Safe (0–100)
}
