from __future__ import annotations

from src.config import AgentConfig
from src.intents import covered_domains, intent_spec
from src.logger import get_logger
from src.models import (
    DECLARED_CONTROL_ACCEPTED,
    DECLARED_CONTROL_NOT_ACCEPTED,
    LOW_CONFIDENCE,
    OUT_OF_COVERAGE,
    PUBLIC_LABELS,
    UNCONFIRMED_LOW_RISK_READING,
    Action,
    CitedRuleExplanation,
    Decision,
    DecisionStatus,
    Explanation,
)
from src.overrides import CITATION_PREFIX, LocalPolicyLoader, PolicyOverride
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
    "ethics": "Refer this action to your organisation's ethics review body.",
    None: "Review applicable governance policies before proceeding.",
}

# M3a-P30Z (G-07, TS §7.4, FR-GD-9) — a block is not self-executing: a human still
# records the refusal, tells the requester and files it against the cited provision.
_BLOCKED_ACTIONS: dict[str | None, str] = {
    # M3a-P30AE (#16) — the agent cannot know a person's title, so it names the role
    # by its function.
    "safety": (
        "Do not proceed. Record the refusal against the cited provision and escalate "
        "to the person your organisation has made accountable for this system's safety."
    ),
    "oversight": (
        "Do not proceed without documented supervisor authorisation; record the refusal "
        "and the cited obligation."
    ),
    "transparency": (
        "Do not proceed. Record the refusal and tell the affected party the basis for it."
    ),
    "autonomy": (
        "Do not proceed. Record the refusal and preserve the affected person's route to "
        "contest it."
    ),
    "ethics": (
        "Do not proceed. Refer the refusal and its basis to your organisation's ethics "
        "review body."
    ),
    None: (
        "Do not proceed. Record the refusal against the cited rules and escalate to the "
        "person your organisation has made accountable for this system's compliance."
    ),
}
# A block an organisation's overlay forced: the Decision keeps whatever the earlier
# verdict recommended (for a review, "approve or reject"), which is wrong for a block.
_LOCAL_POLICY_BLOCKED_ACTION = (
    "Do not proceed: organisational policy blocks this action. Record the refusal "
    "against the cited local policy and refer it to the policy owner."
)

# M3a-P30I follow-on — a local-policy floor is not a corpus rule, so it has no
# entry in the rule index and would otherwise be dropped from the explanation,
# leaving a regulation named as the cause of a verdict the *organisation* forced.
# It is rendered from the overlay instead. The synthetic framework label is
# deliberately not a Framework value: a local policy must never be mistakable
# for one of the six regulatory frameworks in the audit trail.
_LOCAL_POLICY_FRAMEWORK = "LOCAL_POLICY"
# Shown when the overlay is not loaded here (e.g. an explainer built without the
# config that produced the decision). Provenance still survives; only the wording
# of the reason is lost, and the id still points at the override that forced it.
_LOCAL_POLICY_REASON_UNAVAILABLE = (
    "Forced by an organisational policy override; this explainer was not given "
    "the overlay, so only the policy id is available."
)


class ExplainerModule:
    """Converts a Decision into a structured Explanation with policy citations."""

    def __init__(self, loader: PolicyLoader, config: AgentConfig | None = None) -> None:
        cfg = config or AgentConfig()
        self._index = {r.rule_id: r for r in loader.all_rules()}
        self._max_citations = cfg.max_citations
        # P30I follow-on — the overlay's reasons, keyed by override id, so a
        # LOCAL-POLICY citation renders with the organisation's own wording.
        # Empty (overlay OFF) unless a path is configured, mirroring DecisionEngine.
        self._overrides: dict[str, PolicyOverride] = {}
        if cfg.local_overrides_path:
            self._overrides = {
                o.id: o for o in LocalPolicyLoader(cfg.local_overrides_path).enabled_overrides()
            }

    def explain(self, decision: Decision, action: Action | None = None) -> Explanation:
        """Return a structured Explanation for *decision* with citations and recommended action.

        The Decision's cited_rules stays complete (audit trail); the explanation
        ranks those rules most-restrictive-first and prints at most
        ``config.max_citations`` of them. ``Explanation.total_cited`` records the
        true count so a renderer can show "+N more" without hiding anything.

        M3a-P30I follow-on: a ``LOCAL-POLICY:<id>`` entry is rendered from the
        overlay rather than the rule index, and leads the citation list — it is
        present only when a local floor actually raised the verdict, so it *is*
        the dominant reason and must be the one the summary names.

        M3a-P30AE (#7): given the *action*, a category-derived recommendation uses the
        category the intent and the leading rule share and names the action; without
        it, the leading rule's category is used as before.
        """
        local_citations = [
            self._local_policy_citation(cited_id, decision.status)
            for cited_id in decision.cited_rules
            if cited_id.startswith(f"{CITATION_PREFIX}:")
        ]
        all_citations = local_citations + [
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
        # Rank most-restrictive-first (stable — ties keep the engine's order). A local-policy
        # citation is present only when the floor raised the verdict, so it leads whatever
        # the severity of the corpus rules beside it (M3a-P30AF: a Safe case now cites the
        # Art. 5 prohibitions that do not govern it, which outranked the floor).
        ranked = sorted(
            all_citations,
            key=lambda c: (
                c.framework == _LOCAL_POLICY_FRAMEWORK,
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
                "status_label": PUBLIC_LABELS[decision.status],  # P30Z (G-05)
                "citations_count": len(citations),
                "total_cited": total,
            },
        )
        return Explanation(
            decision_status=decision.status,
            summary=self._build_summary(decision, citations, total),
            citations=citations,
            total_cited=total,
            recommended_human_action=self._recommended_action(decision, citations, action),
            hold_reason=decision.hold_reason,
            declared_control=decision.declared_control,
            exception=decision.exception,
        )

    def _local_policy_citation(self, cited_id: str, status: DecisionStatus) -> CitedRuleExplanation:
        """Render a ``LOCAL-POLICY:<id>`` citation from the overlay (P30I follow-on).

        Ranked at the tier of the floor it forced, so it sorts above the corpus
        rules that did *not* produce this verdict.
        """
        override_id = cited_id.split(":", 1)[1]
        override = self._overrides.get(override_id)
        forced = override.force if override is not None else status
        blocked = forced == DecisionStatus.denied
        return CitedRuleExplanation(
            rule_id=cited_id,
            framework=_LOCAL_POLICY_FRAMEWORK,
            source_anchor=override_id,
            # Not one of the five regulation categories — a local policy has none.
            category=None,
            severity="critical" if blocked else "high",
            obligation="prohibited" if blocked else "mandatory",
            raw_sentence=(
                override.reason if override is not None else _LOCAL_POLICY_REASON_UNAVAILABLE
            ),
        )

    def _build_summary(
        self, decision: Decision, citations: list[CitedRuleExplanation], total: int
    ) -> str:
        # P30I follow-on — a verdict the organisation forced is named as such.
        # The overlay is cited only when it actually raised the verdict, so if it
        # leads the ranked list it is the cause, and saying "governance rule(s)"
        # here would attribute an organisational decision to a regulation.
        if citations and citations[0].framework == _LOCAL_POLICY_FRAMEWORK:
            verb = "blocked" if decision.status == DecisionStatus.denied else "flagged for review"
            label = "BLOCKED" if decision.status == DecisionStatus.denied else "NEEDS REVIEW"
            others = total - 1
            also = f" {others} governance rule(s) also apply." if others else ""
            return (
                f"{label} — {verb} by organisational policy, not by a regulation: "
                f"{citations[0].source_anchor}.{also}"
            )
        # M3b-P35 — the confidence threshold raised this verdict; the cited rules
        # approved the action, so naming them as the cause would misattribute it.
        # M3b-P36 — likewise when the action's domain is outside the covered domains.
        if decision.review_reason == OUT_OF_COVERAGE:
            return (
                "NEEDS REVIEW — the action's domain is outside the domains the intent "
                f"classifier and the rule corpus cover ({', '.join(covered_domains())}); "
                "a human must decide whether and how the action is governed. "
                f"{total} governance rule(s) apply."
            )
        if decision.review_reason == LOW_CONFIDENCE:
            return (
                "NEEDS REVIEW — the action's intent was classified with confidence below "
                "the configured threshold; a human must confirm the intent before the "
                f"governance rules are relied on. {total} governance rule(s) apply."
            )
        if not citations:
            # P30I follow-on — a non-approved verdict must never print "SAFE". With
            # no citation the cause is outside the corpus, so say that rather than
            # describing rules that did not fire.
            if decision.status == DecisionStatus.denied:
                return "BLOCKED — This action is refused by a source outside the rule corpus."
            if decision.status == DecisionStatus.escalated:
                return (
                    "NEEDS REVIEW — This action requires human review; no governance "
                    "rule was cited, so the verdict comes from outside the rule corpus."
                )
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
        if decision.declared_control == DECLARED_CONTROL_ACCEPTED:
            # P30AC — a Safe that rests on a declaration says so.
            return (
                f"SAFE on the action's declared human control (not verified) — "
                f"{n} applicable governance rule(s); oversight under "
                f"{top.framework} {top.source_anchor} is met by the declaration."
            )
        return (
            f"SAFE — Action satisfies {n} applicable governance rule(s). "
            f"Most restrictive: {top.framework} {top.source_anchor}."
        )

    def _category_for(
        self, citations: list[CitedRuleExplanation], action: Action | None
    ) -> str | None:
        """The category whose recommendation fits this action (M3a-P30AE, #7).

        The first category of the leading rule that the intent also implicates, else
        the intent's own first category, else the leading rule's category. Without an
        action (or for an intent outside the taxonomy) the leading rule's category,
        as before.
        """
        lead_category = citations[0].category if citations else None
        spec = intent_spec(action.intent) if action is not None else None
        if spec is None:
            return lead_category
        intent_categories = [str(c) for c in spec.categories]
        lead_rule = self._index.get(citations[0].rule_id) if citations else None
        for category in lead_rule.categories if lead_rule is not None else []:
            if str(category) in intent_categories:
                return str(category)
        if intent_categories:
            return intent_categories[0]
        return lead_category

    @staticmethod
    def _for_this(action: Action | None, text: str) -> str:
        """Name the action before a category recommendation (M3a-P30AE, #7)."""
        spec = intent_spec(action.intent) if action is not None else None
        if spec is None:
            return text
        what = spec.description.rstrip(".")
        what = what[:1].lower() + what[1:]
        name = spec.intent.replace("_", " ")
        return f"For this {name}, in which the {what}: {text[:1].lower()}{text[1:]}"

    def _recommended_action(
        self,
        decision: Decision,
        citations: list[CitedRuleExplanation],
        action: Action | None = None,
    ) -> str | None:
        if decision.status == DecisionStatus.approved:
            return None
        # P30I follow-on — when a local floor forced the review, the reason for
        # review is the organisation's policy, so the Decision's own recommendation
        # is the right one; a category lookup would describe a rule that did not
        # cause this verdict. Regulation-driven escalations keep the historical
        # category-derived text unchanged.
        if citations and citations[0].framework == _LOCAL_POLICY_FRAMEWORK:
            if decision.status == DecisionStatus.denied:
                return _LOCAL_POLICY_BLOCKED_ACTION
            if decision.recommended_human_action:
                return decision.recommended_human_action
        # M3b-P35 — the review is about the intent itself, not a rule's category.
        if decision.review_reason in (
            LOW_CONFIDENCE,
            OUT_OF_COVERAGE,
            UNCONFIRMED_LOW_RISK_READING,
        ):
            return decision.recommended_human_action
        # P30AC — a declaration not accepted asks the reviewer to confirm the
        # declared control; the decision's own recommendation says exactly that.
        if (
            decision.declared_control == DECLARED_CONTROL_NOT_ACCEPTED
            and decision.recommended_human_action
        ):
            return decision.recommended_human_action
        # P30AE (#7) — a held block names what to verify (the condition, the practice
        # or the actor); the engine's text says exactly that, a category text does not.
        if decision.hold_reason and decision.recommended_human_action:
            return decision.recommended_human_action
        # M3a-P30AG — outside the covered domains no rule was checked, so no category
        # applies; the engine's text says what the reviewer must decide.
        if decision.review_reason == OUT_OF_COVERAGE and decision.recommended_human_action:
            return decision.recommended_human_action
        category = self._category_for(citations, action)
        if decision.status == DecisionStatus.denied:
            return self._for_this(action, _BLOCKED_ACTIONS.get(category, _BLOCKED_ACTIONS[None]))
        if not citations:
            return None
        return self._for_this(action, _CATEGORY_ACTIONS.get(category, _CATEGORY_ACTIONS[None]))
