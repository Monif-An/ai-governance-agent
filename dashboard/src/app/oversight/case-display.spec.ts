import { makeCase } from '../testing/case.fixture';
import { caseRef, chipClass, reasonText, sortCases, stateText } from './case-display';

describe('case display', () => {
  it('gives each label its own chip class', () => {
    expect(chipClass('Safe')).toBe('chip--safe');
    expect(chipClass('Needs Review')).toBe('chip--needs-review');
    expect(chipClass('Blocked')).toBe('chip--blocked');
  });

  it('names a case by its store id', () => {
    expect(caseRef(makeCase(12, 'Safe'))).toBe('C-12');
  });

  it('puts the hold, then the review reason, first', () => {
    const held = makeCase(1, 'Needs Review');
    held.decision.hold_reason = 'condition';
    held.decision.review_reason = 'low_confidence';
    expect(reasonText(held)).toBe("Held: the rule's condition is not established");
    const low = makeCase(2, 'Needs Review');
    low.decision.review_reason = 'low_confidence';
    expect(reasonText(low)).toBe('Low classifier confidence');
    const unknown = makeCase(3, 'Needs Review');
    unknown.decision.hold_reason = 'something_new';
    expect(reasonText(unknown)).toBe('Held: something_new');
  });

  it('tells organisational policy apart from a regulation', () => {
    const local = { rule_id: 'LOCAL-POLICY:x', framework: 'LOCAL_POLICY', source_anchor: 'x' };
    expect(reasonText(makeCase(1, 'Blocked'))).toBe('Prohibited by the cited rule');
    expect(reasonText(makeCase(2, 'Blocked', { leading_citation: local }))).toBe(
      "Blocked by the organisation's policy",
    );
    expect(reasonText(makeCase(3, 'Needs Review'))).toBe('Human oversight required');
    expect(reasonText(makeCase(4, 'Needs Review', { leading_citation: local }))).toBe(
      "Review required by the organisation's policy",
    );
  });

  it('marks Safe cases by their coverage', () => {
    const none = makeCase(1, 'Safe', { leading_citation: null });
    none.decision.coverage = 'no_rule_coverage';
    const outside = makeCase(2, 'Safe', { leading_citation: null });
    outside.decision.coverage = 'out_of_coverage';
    expect(reasonText(none)).toBe('No rule applies');
    expect(reasonText(outside)).toBe('Outside the covered domains');
    expect(reasonText(makeCase(3, 'Safe'))).toBe('Cited rules satisfied');
  });

  it('describes the review state', () => {
    expect(stateText(makeCase(1, 'Safe'))).toBe('No review needed');
    expect(stateText(makeCase(2, 'Blocked'))).toBe('Awaiting review');
    const reviewed = makeCase(3, 'Blocked', {
      state: 'reviewed',
      review: {
        reviewer_id: 'rev-supervisor',
        verdict: 'reject',
        notes: '',
        policy_rule_id: null,
        timestamp: 't',
        agrees_with_agent: true,
      },
    });
    expect(stateText(reviewed)).toBe('Reviewed: reject');
  });

  it('sorts without changing the input', () => {
    const cases = [
      makeCase(1, 'Blocked', { domain: 'healthcare', intent: 'triage_decision' }),
      makeCase(2, 'Safe', { domain: 'education', intent: 'feedback_generation' }),
      makeCase(3, 'Needs Review', { domain: 'education', intent: 'grade_override' }),
      makeCase(4, 'Blocked', { domain: 'education', intent: 'proctoring_flag' }),
    ];
    const ids = (key: Parameters<typeof sortCases>[1]) => sortCases(cases, key).map((c) => c.id);
    expect(ids('newest')).toEqual([4, 3, 2, 1]);
    expect(ids('severity')).toEqual([4, 1, 3, 2]);
    expect(ids('domain')).toEqual([4, 3, 2, 1]);
    expect(ids('intent')).toEqual([2, 3, 4, 1]);
    expect(cases.map((c) => c.id)).toEqual([1, 2, 3, 4]);
  });
});
