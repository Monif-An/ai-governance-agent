export interface Explanation {
  framework: 'EU AI Act' | 'NIST AI RMF' | 'India AI Sutras' | 'China AI Regulations';
  articleAnchor: string;
  ruleCategory: string;
  rationale: string;
  recommendedAction: string;
}
