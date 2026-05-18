from __future__ import annotations

from src.models import Action, Obligation, Rule, Severity
from src.policy_loader import PolicyLoader

_SEVERITY_RANK: dict[Severity, int] = {
    Severity.critical: 4,
    Severity.high: 3,
    Severity.medium: 2,
    Severity.low: 1,
}
_OBLIGATION_RANK: dict[Obligation, int] = {
    Obligation.prohibited: 4,
    Obligation.mandatory: 3,
    Obligation.recommended: 2,
    Obligation.permitted: 1,
}


class RuleEngine:
    """Pure rule matcher: given an Action, returns all matching Rules
    from the corpus sorted most-restrictive-first.

    Pure means evaluate() is deterministic and side-effect-free;
    given the same Action and the same loaded corpus it always returns
    the same ordered list.
    """

    def __init__(self, loader: PolicyLoader) -> None:
        self._loader = loader

    def evaluate(self, action: Action) -> list[Rule]:
        """Return rules that match *action*, sorted most-restrictive-first.

        Matching criteria (both must hold):
          1. action.domain is in rule.applicable_domains
          2. rule.affected_actors is empty (universal) OR action.actor is in it
        """
        candidates = self._loader.query_by_domain(action.domain)
        matched = [
            r for r in candidates if not r.affected_actors or action.actor in r.affected_actors
        ]
        matched.sort(
            key=lambda r: (_SEVERITY_RANK[r.severity], _OBLIGATION_RANK[r.obligation]),
            reverse=True,
        )
        return matched
