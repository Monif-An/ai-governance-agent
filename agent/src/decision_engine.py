from __future__ import annotations

from src.intents import categories_for_intent, expected_autonomy_for_intent
from src.logger import get_logger
from src.models import (
    Action,
    ActionContext,
    Decision,
    DecisionStatus,
    Obligation,
    Rule,
    Severity,
    autonomy_satisfies,
)
from src.rule_engine import RuleEngine

_log = get_logger(__name__)

# M3a-P30E Part C — the fail-safe default when relevance cannot be established.
# If a block-worthy rule has no categories, or the action's intent is not mapped
# to any category, its relevance to the intent is unknown. Defaulting to True
# means "still applies / still blocks": the safety principle (never silently drop
# a real block) is preserved. Confirmed decision — see point30E_plan.md §4.5.4 / Q7.
_UNTYPED_RULE_APPLIES = True


class DecisionEngine:
    """Maps a structured Action to a governance Decision.

    Applies three thresholds in priority order (most-restrictive-wins):
      1. Any matched rule with Severity.critical OR Obligation.prohibited that is
         *relevant to the action's intent* → DecisionStatus.denied   (Blocked)
      2. Any *relevant* rule with oversight_required
                                            → DecisionStatus.escalated (Needs Review)
      3. No such rule                       → DecisionStatus.approved  (Safe)

    M3a-P30E Part C — intent-relevant blocking. The RuleEngine safety net keeps
    every critical/prohibited rule in ``matched`` regardless of the intent (so the
    audit trail is complete). Relevance scoping is applied here, to the *verdict*
    only: a prohibition blocks only an action its categories actually govern, so a
    domain-wide prohibition (e.g. social scoring) no longer denies an unrelated
    benign action (e.g. feedback generation). Untyped rules and unmapped intents
    fall back to ``_UNTYPED_RULE_APPLIES`` (still blocks) — fail-safe.

    M3a-P30G — context-aware decisions (Layer 2). The action's free ``payload`` is
    validated into an :class:`ActionContext`; when a *relevant oversight* rule
    fires and the action already carries human control at or above what the intent
    expects (:func:`autonomy_satisfies`), Needs Review is downgraded to Safe. This
    is strictly a downgrade of the oversight path — context can *never* clear a
    block, and absent/weak/unspecified context leaves the rule-derived verdict
    unchanged. So a benign instance of an intent (a human-gated ``grade_override``)
    can be Safe while a risky instance (fully autonomous) stays Needs Review.
    """

    def __init__(self, engine: RuleEngine) -> None:
        self._engine = engine

    def classify(self, action: Action) -> Decision:
        """Return a Decision for *action* based on matching governance rules."""
        matched: list[Rule] = self._engine.evaluate(action)

        intent_categories = categories_for_intent(action.intent)
        # M3a-P30G — the validated Layer-2 view of the action's free payload.
        context = ActionContext.from_payload(action.payload)

        def _relevant(rule: Rule) -> bool:
            """True if *rule* governs this action's intent (Part C)."""
            if intent_categories is None:  # unmapped intent — cannot scope
                return _UNTYPED_RULE_APPLIES
            if not rule.categories:  # untyped rule — cannot judge relevance
                return _UNTYPED_RULE_APPLIES
            return bool(set(rule.categories) & intent_categories)

        block_rules = [
            r
            for r in matched
            if (r.severity == Severity.critical or r.obligation == Obligation.prohibited)
            and _relevant(r)
        ]

        if not matched:
            decision = Decision(
                status=DecisionStatus.approved,
                rationale="No applicable governance rules found for this action.",
                cited_rules=[],
            )
        elif block_rules:
            top = block_rules[0]
            trigger = (
                "prohibited action"
                if top.obligation == Obligation.prohibited
                else f"{top.severity} severity"
            )
            decision = Decision(
                status=DecisionStatus.denied,
                rationale=(
                    f"Action blocked by {top.framework} {top.source_anchor}: "
                    f"{top.obligation} obligation ({trigger})."
                ),
                cited_rules=[r.rule_id for r in block_rules],
            )
        else:
            oversight_rules = [r for r in matched if r.oversight_required and _relevant(r)]
            if oversight_rules:
                top_o = oversight_rules[0]
                # M3a-P30G — context-aware downgrade of the oversight path ONLY.
                # An oversight obligation is *satisfied* when the action already
                # carries human control equal to or stronger than the intent
                # expects; then Needs Review -> Safe. This never touches the block
                # path above (a prohibited practice is not cleared by a declared
                # safeguard — §4 anti-loophole invariant), and an unmapped intent
                # (expected is None) or unspecified context never downgrades.
                expected = expected_autonomy_for_intent(action.intent)
                oversight_satisfied = expected is not None and autonomy_satisfies(
                    context.autonomy_level, expected
                )
                if oversight_satisfied:
                    decision = Decision(
                        status=DecisionStatus.approved,
                        rationale=(
                            f"Oversight required by {top_o.framework} {top_o.source_anchor} "
                            f"is satisfied by the action's declared human control "
                            f"(autonomy_level='{context.autonomy_level}', at or above the "
                            f"'{expected}' this intent expects); no blocking rule applies "
                            "(P30G context-aware downgrade)."
                        ),
                        cited_rules=[r.rule_id for r in oversight_rules],
                    )
                else:
                    decision = Decision(
                        status=DecisionStatus.escalated,
                        rationale=(
                            f"Human oversight required by {top_o.framework} {top_o.source_anchor}: "
                            f"{top_o.obligation} obligation mandates supervisory review."
                        ),
                        cited_rules=[r.rule_id for r in oversight_rules],
                        recommended_human_action=(
                            "Review the cited rules and approve or reject the action "
                            "before it proceeds."
                        ),
                    )
            else:
                decision = Decision(
                    status=DecisionStatus.approved,
                    rationale=(
                        f"Action satisfies {len(matched)} applicable rule(s); none block or "
                        f"require oversight for intent '{action.intent}'. Any critical or "
                        "prohibited rules in the applicable set do not govern this intent's "
                        "categories (P30E intent-relevant scoping)."
                    ),
                    cited_rules=[r.rule_id for r in matched],
                )

        _log.info(
            "governance_decision",
            extra={
                "intent": action.intent,
                "actor": action.actor,
                "domain": action.domain,
                "status": str(decision.status),
                "cited_rules_count": len(decision.cited_rules),
                # P30G — the parsed context that fed the decision (audit trail).
                "context_autonomy_level": str(context.autonomy_level),
                "context_human_in_the_loop": context.human_in_the_loop,
            },
        )
        return decision
