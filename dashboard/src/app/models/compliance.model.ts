export interface ComplianceStatus {
  status: string;        // e.g. "Compliant"
  activeCases: number;   // e.g. 5
  policies: string[];    // e.g. ["EU AI Act", "NIST RMF"]
}
