from __future__ import annotations

from src.config import AgentConfig
from src.logger import get_logger
from src.models import (
    CitedRuleExplanation,
    Decision,
    DecisionStatus,
    Explanation,
)
from src.policy_loader import PolicyLoader

_log = get_logger(__name__)

# P30E Part A — citation ranking keys (by string value, mirroring RuleEngine's
# _SEVERITY_RANK / _OBLIGATION_RANK so the printed order matches the engine's
# precedence rather than inventing a second scheme).
_SEVERITY_RANK: dict[str, int] = {"critical": 4, "high": 3, "medium": 2, "low": 1}
_OBLIGATION_RANK: dict[str, int] = {
    "prohibited": 4,
    "mandatory": 3,
    "recommended": 2,
    "permitted": 1,
}

_CATEGORY_ACTIONS: dict[str | None, str] = {
    "safety": "Conduct a safety impact assessment before proceeding.",
    "oversight": "Establish a human review checkpoint for this action.",
    "transparency": "Document the decision rationale and ensure it is auditable.",
    "autonomy": "Preserve the user's right to contest or override this decision.",
    "ethics": "Refer to the ethics committee for review of this action.",
    None: "Review applicable governance policies before proceeding.",
}


class ExplainerModule:
    """Converts a Decision into a structured Explanation with policy citations."""

    def __init__(self, loader: PolicyLoader, config: AgentConfig | None = None) -> None:
        self._index = {r.rule_id: r for r in loader.all_rules()}
        self._max_citations = (config or AgentConfig()).max_citations

    def explain(self, decision: Decision) -> Explanation:
        """Return a structured Explanation for *decision* with citations and recommended action.

        The Decision's cited_rules stays complete (audit trail); the explanation
        ranks those rules most-restrictive-first and prints at most
        ``config.max_citations`` of them. ``Explanation.total_cited`` records the
        true count so a renderer can show "+N more" without hiding anything.
        """
        all_citations = [
            CitedRuleExplanation(
                rule_id=r.rule_id,
                framework=r.framework,
                source_anchor=r.source_anchor,
                category=r.category,
                severity=r.severity,
                obligation=r.obligation,
                raw_sentence=r.raw_sentence,
            )
            for rule_id in decision.cited_rules
            if (r := self._index.get(rule_id)) is not None
        ]
        total = len(all_citations)
        # Rank most-restrictive-first (stable — ties keep the engine's order).
        ranked = sorted(
            all_citations,
            key=lambda c: (
                _SEVERITY_RANK.get(c.severity, 0),
                _OBLIGATION_RANK.get(c.obligation, 0),
            ),
            reverse=True,
        )
        citations = ranked[: self._max_citations]
        _log.info(
            "governance_explanation",
            extra={
                "decision_status": str(decision.status),
                "citations_count": len(citations),
                "total_cited": total,
            },
        )
        return Explanation(
            decision_status=decision.status,
            summary=self._build_summary(decision, citations, total),
            citations=citations,
            total_cited=total,
            recommended_human_action=self._recommended_action(decision, citations),
        )

    def _build_summary(
        self, decision: Decision, citations: list[CitedRuleExplanation], total: int
    ) -> str:
        if not citations:
            return "SAFE — No applicable governance rules found for this action."
        top = citations[0]
        n = total
        if decision.status == DecisionStatus.denied:
            return (
                f"BLOCKED — {n} critical governance rule(s) prohibit this action. "
                f"Dominant rule: {top.framework} {top.source_anchor}."
            )
        if decision.status == DecisionStatus.escalated:
            return (
                f"NEEDS REVIEW — {n} governance rule(s) mandate human oversight. "
                f"Dominant rule: {top.framework} {top.source_anchor}."
            )
        return (
            f"SAFE — Action satisfies {n} applicable governance rule(s). "
            f"Most restrictive: {top.framework} {top.source_anchor}."
        )

    def _recommended_action(
        self, decision: Decision, citations: list[CitedRuleExplanation]
    ) -> str | None:
        if decision.status != DecisionStatus.escalated or not citations:
            return None
        category = citations[0].category
        return _CATEGORY_ACTIONS.get(category, _CATEGORY_ACTIONS[None])
