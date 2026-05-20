from __future__ import annotations

from src.logger import get_logger
from src.models import Action, Decision, DecisionStatus, Rule, Severity
from src.rule_engine import RuleEngine

_log = get_logger(__name__)


class ActionClassifier:
    """Maps a structured Action to a governance Decision.

    Applies three thresholds in priority order:
      1. Any matched rule with Severity.critical   → DecisionStatus.denied   (Blocked)
      2. Any matched rule with oversight_required  → DecisionStatus.escalated (Needs Review)
      3. No such rule                              → DecisionStatus.approved  (Safe)
    """

    def __init__(self, engine: RuleEngine) -> None:
        self._engine = engine

    def classify(self, action: Action) -> Decision:
        """Return a Decision for *action* based on matching governance rules."""
        matched: list[Rule] = self._engine.evaluate(action)

        if not matched:
            decision = Decision(
                status=DecisionStatus.approved,
                rationale="No applicable governance rules found for this action.",
                cited_rules=[],
            )
        elif matched[0].severity == Severity.critical:
            top = matched[0]
            blocking = [r for r in matched if r.severity == Severity.critical]
            decision = Decision(
                status=DecisionStatus.denied,
                rationale=(
                    f"Action blocked by {top.framework} {top.source_anchor}: "
                    f"{top.obligation} obligation at critical severity."
                ),
                cited_rules=[r.rule_id for r in blocking],
            )
        else:
            oversight_rules = [r for r in matched if r.oversight_required]
            if oversight_rules:
                top_o = oversight_rules[0]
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
                top = matched[0]
                decision = Decision(
                    status=DecisionStatus.approved,
                    rationale=(
                        f"Action satisfies {len(matched)} applicable rule(s). "
                        f"Most restrictive: {top.framework} {top.source_anchor} "
                        f"({top.severity} severity, {top.obligation})."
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
            },
        )
        return decision
