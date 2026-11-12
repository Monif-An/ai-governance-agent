import { makeCase } from '../testing/case.fixture';
import {
  agreementLine,
  caseRef,
  chipClass,
  confidenceText,
  contextLines,
  contextNoteText,
  coverageText,
  declaredControlText,
  isPlaceholderTarget,
  rolesText,
  reasonText,
  sortCases,
  stateText,
  uncertainIntentText,
  verdictMeaning,
  verdictText,
} from './case-display';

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

  it('names the free-text hold on a low-risk reading', () => {
    const held = makeCase(1, 'Needs Review');
    held.decision.review_reason = 'unconfirmed_low_risk_reading';
    expect(reasonText(held)).toBe('Free-text reading not confirmed (not high-risk)');
  });

  it('names a declared human control after the stronger reasons', () => {
    const notAccepted = makeCase(1, 'Needs Review');
    notAccepted.decision.declared_control = 'not_accepted';
    expect(reasonText(notAccepted)).toBe('Declared human control not accepted: confirm it');
    const accepted = makeCase(2, 'Safe');
    accepted.decision.declared_control = 'accepted';
    expect(reasonText(accepted)).toBe('Safe on a declared human control (not verified)');
    notAccepted.decision.review_reason = 'low_confidence';
    expect(reasonText(notAccepted)).toBe('Low classifier confidence');
    expect(declaredControlText(makeCase(3, 'Needs Review'))).toBeNull();
    expect(declaredControlText(accepted)).toContain('has not verified it');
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
    expect(stateText(reviewed)).toBe('Reviewed: Uphold block');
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
  it('puts coverage into words, and passes an unknown value through', () => {
    expect(coverageText('covered')).toBe('Covered: rules of the corpus apply to this action');
    expect(coverageText('no_rule_coverage')).toBe('No rule of the corpus applies to this action');
    expect(coverageText('out_of_coverage')).toBe('Outside the domains the agent covers');
    expect(coverageText('new_value')).toBe('new_value');
  });

  it('writes the declared context one field per line', () => {
    expect(contextLines({})).toEqual([]);
    expect(contextLines({ human_in_the_loop: false, safeguards: [], autonomy_level: 'fully_autonomous' })).toEqual([
      'human in the loop: no',
      'safeguards: none',
      'autonomy level: fully autonomous',
    ]);
  });

  it('gives the classifier confidence only for free text, and flags it below the threshold', () => {
    expect(confidenceText(makeCase(1, 'Safe'))).toBeNull();
    expect(confidenceText(makeCase(2, 'Needs Review', { intent_confidence: 0.912 }))).toBe('Classifier confidence 0.91');
    expect(confidenceText(makeCase(3, 'Needs Review', { intent_confidence: 0.4, below_threshold: true }))).toBe(
      'Classifier confidence 0.40, below the threshold',
    );
  });

  it("says what each verdict does to the action, by the agent's label", () => {
    expect(verdictText('approve', 'Needs Review')).toBe('Approve');
    expect(verdictText('reject', 'Needs Review')).toBe('Stop the action');
    expect(verdictText('reject', 'Blocked')).toBe('Uphold block');
    expect(verdictText('override', 'Blocked')).toBe('Override');
    expect(rolesText(['supervisor'])).toBe('a supervisor');
    expect(rolesText(['supervisor', 'domain_reviewer'])).toBe('a supervisor or a domain reviewer');
    expect(rolesText(['auditor_role'])).toBe('auditor role');
    expect(verdictMeaning('approve', 'Needs Review')).toBe('The action proceeds with your sign-off.');
    expect(verdictMeaning('reject', 'Needs Review')).toBe('The action is stopped.');
    expect(verdictMeaning('reject', 'Blocked')).toBe('The block is upheld.');
    expect(verdictMeaning('override', 'Blocked')).toBe('The action proceeds against the block.');
  });
  it('says how the human decision relates to the agent, and nothing to agree with on Needs Review', () => {
    expect(agreementLine(null, 'Needs Review')).toBe('The agent asked for this human decision (Needs Review, unchanged)');
    expect(agreementLine(true, 'Blocked')).toBe("Upholds the agent's decision (Blocked, unchanged)");
    expect(agreementLine(false, 'Blocked')).toBe("Departs from the agent's decision (Blocked, unchanged)");
  });
  it('flags a target that does not name the affected party', () => {
    expect(['x', 'X', '', ' ', 'p'].map(isPlaceholderTarget)).toEqual([true, true, true, true, true]);
    expect(['student', 'patient', 'ab'].map(isPlaceholderTarget)).toEqual([false, false, false]);
  });

  it('writes the uncertain-intent line only below the threshold', () => {
    const below = makeCase(1, 'Needs Review', {
      intent_confidence: 0.42,
      below_threshold: true,
      agent_versions: { confidence_threshold: 0.6 },
    });
    expect(uncertainIntentText(below)).toBe('Intent uncertain: classifier confidence 0.42, below the threshold 0.60');
    expect(uncertainIntentText({ ...below, agent_versions: {} })).toBe(
      'Intent uncertain: classifier confidence 0.42, below the threshold',
    );
    expect(uncertainIntentText(makeCase(2, 'Needs Review', { intent_confidence: 0.9 }))).toBeNull();
    expect(uncertainIntentText(makeCase(3, 'Needs Review'))).toBeNull();
  });
  it('says that a contradicted Safe case needs a human, and writes context notes in words', () => {
    const c = makeCase(1, 'Safe', { case_review_reason: 'contradictory_declared_context' });
    expect(reasonText(c)).toBe('Review required: contradictory declared context');
    const blocked = makeCase(2, 'Blocked', { case_review_reason: 'contradictory_declared_context' });
    expect(reasonText(blocked)).toBe('Prohibited by the cited rule');
    expect(contextLines({ human_in_the_loop: null, autonomy_level: null })).toEqual([
      'human in the loop: not stated',
      'autonomy level: not stated',
    ]);
    expect(
      contextNoteText({ field: 'autonomy_level', submitted: null, read: 'human_in_the_loop', kind: 'inferred', reason: 'a human in the loop implies the autonomy level human_in_the_loop' }),
    ).toBe('autonomy level was not stated; the agent read human in the loop, because a human in the loop implies the autonomy level human_in_the_loop.');
  });
});
