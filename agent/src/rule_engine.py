from __future__ import annotations

from src.config import AgentConfig, PrecedencePolicy
from src.intents import categories_for_intent
from src.models import Action, Obligation, Rule, Severity
from src.parties import AUTHORITY, DEPLOYER, OPERATOR, canonical_party
from src.policy_loader import PolicyLoader
from src.system_kinds import governs, is_high_risk, is_high_risk_duty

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


def _binds(rule: Rule, actor: str) -> bool:
    """True when *rule* binds an action taken by *actor* (canonical form; P30AD)."""
    if rule.rule_kind == "exception":
        return False
    party = rule.obligated_party
    if party is None:
        mentioned = {canonical_party(a) or a for a in rule.affected_actors}
        return not rule.affected_actors or actor in mentioned
    if party == AUTHORITY:
        return False
    return party in (actor, OPERATOR)


class RuleEngine:
    """Pure rule matcher: given an Action, returns all matching Rules
    from the corpus sorted most-restrictive-first.

    Pure means evaluate() is deterministic and side-effect-free;
    given the same Action and the same loaded corpus it always returns
    the same ordered list.
    """

    def __init__(self, loader: PolicyLoader, config: AgentConfig | None = None) -> None:
        self._loader = loader
        self._config = config or AgentConfig()

    def evaluate(self, action: Action) -> list[Rule]:
        """Return rules that match *action*, ordered per the configured precedence policy.

        Matching keys (conjunction):
          1. rule.applicable_domains contains action.domain OR any scope tag that
             domain inherits (config.domain_inheritance; P30D). Education and
             healthcare inherit high_risk_systems, so EU AI Act high-risk rules
             reach the MVP domains instead of being unreachable.
          2. the rule binds the action's actor (M3a-P30AD, the supervisor's pre-freeze
             memo D-2 / D-4): a rule with an ``obligated_party`` applies only to that
             party (``operator``: any operator); an authority's duty never decides an
             operator's action; a rule whose party is unknown keeps the earlier test,
             affected_actors empty (universal) OR the action's actor among them. Actors
             are compared in canonical form, so "deployers" matches "deployer", and an
             actor that names no role of the Act is matched as the deployer. A
             carve-out (``rule_kind == "exception"``) is never matched on its own.
          3. config.active_frameworks (if set) contains rule.framework
          4. intent scoping — applied only when action.intent is mapped: keep a rule
             when ANY of its categories is implicated by the intent (v1.2.0 multi-label),
             OR it is untyped (no categories), OR it is block-worthy (critical severity or
             prohibited). The safety net means scoping can narrow the review set
             but never drops a rule that could block. Unmapped intents skip this step.
             M3a-P30AF (AF-1): for a high-risk action the duties for high-risk
             systems are kept whatever their categories: the Act imposes them on the
             system, not on one kind of action.
          5. the rule governs the kind of system the action is (M3a-P30AF, the
             supervisor's second sheet): its part of the EU AI Act governs every system,
             or high-risk systems and the action is one, or the Art. 50 type the action
             is; duties of general-purpose models and of authorities never apply.
             Rules outside the EU AI Act, and actions outside the table, are unchanged.

        Ordering follows config.precedence_policy (default most-restrictive-wins).
        With the default AgentConfig(), this is byte-for-byte the historical behaviour.
        """
        candidates = self._loader.query_for_domains(self._config.domains_for(action.domain))
        # D-8 (P30AD addendum A): an actor that names no role of the Act (a teacher,
        # a clinician, a school, a hospital) uses the system under a deployer's
        # authority (Art. 26), so it is matched as the deployer; otherwise a rule with
        # a known party would never bind it and its actions would fail open.
        actor = canonical_party(action.actor) or DEPLOYER
        matched = [r for r in candidates if _binds(r, actor)]
        active = self._config.active_frameworks
        if active is not None:
            matched = [r for r in matched if r.framework in active]
        matched = [r for r in matched if governs(r, action.intent)]
        intent_categories = categories_for_intent(action.intent)
        high_risk = is_high_risk(action.intent)
        if intent_categories is not None:
            matched = [
                r
                for r in matched
                if set(r.categories) & intent_categories
                or not r.categories
                or r.severity == Severity.critical
                or r.obligation == Obligation.prohibited
                or (high_risk and is_high_risk_duty(r))
            ]
        return self._order(matched)

    def _order(self, matched: list[Rule]) -> list[Rule]:
        # Stable sorts — ties keep input order under every policy (preserves exact parity
        # with the historical `sort(..., reverse=True)` for most_restrictive_wins).
        policy = self._config.precedence_policy
        if policy == PrecedencePolicy.most_restrictive_wins:
            matched.sort(
                key=lambda r: (_SEVERITY_RANK[r.severity], _OBLIGATION_RANK[r.obligation]),
                reverse=True,
            )
        elif policy == PrecedencePolicy.most_permissive:
            matched.sort(
                key=lambda r: (_SEVERITY_RANK[r.severity], _OBLIGATION_RANK[r.obligation]),
            )
        else:  # jurisdiction_priority
            rank = {fw: i for i, fw in enumerate(self._config.jurisdiction_order)}
            fallback = len(rank)
            matched.sort(
                key=lambda r: (
                    rank.get(r.framework, fallback),
                    -_SEVERITY_RANK[r.severity],
                    -_OBLIGATION_RANK[r.obligation],
                )
            )
        return matched
