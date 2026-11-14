from __future__ import annotations

from src.conditions import exception_of, full_condition
from src.config import AgentConfig
from src.intents import categories_for_intent, covered_domains, expected_autonomy_for_intent
from src.logger import get_logger
from src.models import (
    COVERED,
    DECLARED_CONTROL_ACCEPTED,
    DECLARED_CONTROL_NOT_ACCEPTED,
    LOW_CONFIDENCE,
    NO_RULE_COVERAGE,
    OUT_OF_COVERAGE,
    PUBLIC_LABELS,
    UNCONFIRMED_LOW_RISK_READING,
    Action,
    ActionContext,
    AutonomyLevel,
    Decision,
    DecisionStatus,
    Obligation,
    Rule,
    Severity,
    autonomy_satisfies,
)
from src.overrides import CITATION_PREFIX, LocalPolicyLoader, PolicyOverride, strictness
from src.parties import DEPLOYER, PROVIDER, canonical_party
from src.practices import practice_for_clause, practice_level
from src.rule_engine import RuleEngine
from src.system_kinds import is_high_risk, is_high_risk_duty, kinds_of

_log = get_logger(__name__)

# M3a-P30E Part C — the fail-safe default when relevance cannot be established.
# If a block-worthy rule has no categories, or the action's intent is not mapped
# to any category, its relevance to the intent is unknown. Defaulting to True
# means "still applies / still blocks": the safety principle (never silently drop
# a real block) is preserved. Confirmed decision — see point30E_plan.md §4.5.4 / Q7.
_UNTYPED_RULE_APPLIES = True

# M3a-P30J Part A — subjects the extractor leaves as pronouns. A block-worthy rule
# whose subject is one of these AND whose affected_actors came out empty was never
# resolved to a real actor, so treating it as universal (it blocks everyone) is a
# parse failure, not a drafting choice. Distinguished from a genuinely subject-less
# universal prohibition (e.g. an Article 5 chapeau, whose `actor` is not a pronoun),
# which still blocks. A curated resolution (corpus/taxonomy/actor_resolution.json)
# handles the known cases at enrich time; this is the fail-safe for the rest.
_PRONOUN_SUBJECTS = frozenset(
    {
        "they",
        "it",
        "he",
        "she",
        "we",
        "i",
        "you",
        "them",
        "these",
        "those",
        "this",
        "that",
        "one",
        "who",
        "which",
        "such",
    }
)


def _block_worthy(rule: Rule) -> bool:
    """True if *rule* is a hard-stop candidate — critical severity or a prohibition."""
    return rule.severity == Severity.critical or rule.obligation == Obligation.prohibited


def _is_inert_blocker(rule: Rule) -> bool:
    """True if *rule* is block-worthy but scopeable by neither relevance key (P30H).

    A prohibition carrying no practice tag and no category from its own sentence
    cannot be tied to an intent by either key, so for a *mapped* intent it is inert
    rather than blanket-blocking. Shared with ``TestInertBlockerGuard``, which pins
    the set it matches corpus-wide: the guard and ``_relevant`` cannot drift apart.
    """
    return (
        _block_worthy(rule) and practice_for_clause(rule.clause_id) is None and not rule.categories
    )


def _held_review_reason(rule: Rule) -> str | None:
    """Why a would-be blocker should be *held for review* rather than hard-block (P30J).

    Returns ``"actor_unresolved"`` (Part A — pronoun subject, empty actor set),
    ``"condition"`` (Part C — a conditional prohibition whose condition the action
    context cannot verify), or ``None`` (a genuine unconditional block).
    """
    if not rule.affected_actors and (rule.actor or "").lower() in _PRONOUN_SUBJECTS:
        return "actor_unresolved"
    if rule.condition:
        return "condition"
    return None


# M3a-P30AF (plan D-6) — among the oversight duties, the party's own Chapter III
# oversight article leads: Art. 14 (human oversight by design) for a provider, Art. 26
# (deployer obligations) for a deployer; otherwise the order is the precedence policy's.
_OWN_OVERSIGHT_ARTICLE = {PROVIDER: "EU-Art14", DEPLOYER: "EU-Art26"}


def _own_article_first(rules: list[Rule], actor: str) -> list[Rule]:
    prefix = _OWN_OVERSIGHT_ARTICLE.get(actor)
    if prefix is None:
        return rules
    return sorted(rules, key=lambda r: 0 if r.source_anchor.startswith(prefix) else 1)


def _high_risk_note(intent: str) -> str:
    """The basis on which the action is a high-risk system, for the rationale (P30AF)."""
    kinds = kinds_of(intent)
    if not kinds or not kinds["high_risk"]:
        return ""
    note = f" The action is a high-risk AI system under {kinds['basis']}"
    if kinds["conditional"]:
        note += "; the case does not say otherwise, so it is treated as high-risk"
    return note + "."


def _not_high_risk_note(intent: str) -> str:
    """Why the duties for high-risk systems do not govern the action (P30AF)."""
    kinds = kinds_of(intent)
    if not kinds or kinds["high_risk"]:
        return ""
    return (
        " The action is not a high-risk AI system (no Annex III or Art. 6(1) listing "
        "applies), so the duties for high-risk systems do not govern it."
    )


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
    validated into an :class:`ActionContext` and read on the oversight path only —
    context can *never* clear a block, and absent/weak/unspecified context leaves
    the rule-derived verdict unchanged.

    M3a-P30AC — a declared context is not evidence. When a *relevant oversight*
    rule fires and the declared human control is at or above what the intent
    expects (:func:`autonomy_satisfies`), the declaration clears oversight (Safe,
    ``declared_control="accepted"``) **only for an intent whose nature is
    advisory** (taxonomy ``expected_autonomy == advisory``: the system drafts or
    suggests, a person acts). For an intent that acts on a person (expected
    ``human_in_the_loop`` / ``human_on_the_loop``) the declaration is recorded and
    the case stays Needs Review (``declared_control="not_accepted"``): a human
    confirms the declared control. So a ``grade_override`` is Needs Review whatever
    it declares, while an advisory ``feedback_generation`` declared as such is Safe.

    M3a-P30J — conditional & actor-scoped matching. The block-worthy set is
    partitioned: a *hard* block denies, but a block *held for review* escalates to
    Needs Review instead. Two reasons hold a block: an **unresolved pronoun
    subject** with an empty actor set (Part A — the rule was never resolved to a
    real actor, so it must not block universally; a curated map resolves the known
    cases at enrich time and this is the fail-safe for the rest), and an
    **unverified conditional prohibition** (Part C — the ``condition`` field is
    populated but not established by the action context, so the rule is a review
    flag, not a blanket denial). A held escalation is *not* subject to the P30G
    context downgrade — a would-be prohibition is not cleared by a declared
    safeguard. (Part B, splitting a coordinated mandate+prohibition into two rules,
    happens upstream at parse time.)

    M3a-P30L — fail-open posture (documented, not changed). The practice key is
    locally fail-open (an intent with no cell for a coded practice makes that
    prohibition inert), and an untyped *uncoded* prohibition is inert (P30H §4.1).
    The decision was to **keep inert** — the reviewed alternative (escalate) was
    measured to collapse the benign-context Safe set to zero. Net safety is
    preserved because an *unrecognised* intent still hits the category fail-safe
    (`_UNTYPED_RULE_APPLIES`): measured across every actor, every declared autonomy
    level and both MVP domains, such an intent is **never approved**. That is the
    invariant. It resolves to *denied* only where an actor-scoped untyped
    prohibition happens to match — today that is `provider` alone, via the single
    rule EU-73(6)-1335-R03b — and to *escalated* for every other actor; denied is the
    stronger case, not the rule. The inert set is pinned corpus-wide by
    ``TestInertBlockerGuard`` and the posture by
    ``test_unrecognised_intent_is_fail_safe`` so neither can drift silently.

    M3a-P30I — local-policy overlay (tighten-only). After the regulation verdict is
    computed, an optional organisational overlay is applied as the final pass. Each
    override floors a *named* case to at least ``escalated`` or ``denied`` using the
    same most-restrictive-wins rank, so it can raise strictness (Safe -> Needs
    Review -> Blocked) but never lower it — a floor weaker than the regulation
    verdict is a no-op, and ``approved`` is not a permitted floor. The overlay is
    OFF unless ``AgentConfig.local_overrides_path`` is set, so a bare
    ``DecisionEngine(engine)`` is byte-for-byte the historical behaviour. A forced
    verdict is labelled as local policy and cited as ``LOCAL-POLICY:<id>``, never
    attributed to a framework — the regulation and organisational policy stay
    distinguishable in the audit trail (see point30I_plan.md).
    """

    def __init__(self, engine: RuleEngine, config: AgentConfig | None = None) -> None:
        self._engine = engine
        self._config = config or AgentConfig()
        # P30I — the tighten-only local-policy overlay. Empty (overlay OFF) unless a
        # path is configured; loaded once at construction, enabled overrides only.
        self._overrides: list[PolicyOverride] = []
        if self._config.local_overrides_path:
            self._overrides = LocalPolicyLoader(
                self._config.local_overrides_path
            ).enabled_overrides()

    def classify(self, action: Action) -> Decision:
        """Return a Decision for *action* based on matching governance rules."""
        matched: list[Rule] = self._engine.evaluate(action)

        intent_categories = categories_for_intent(action.intent)
        # M3a-P30AF — whether the action is a high-risk AI system (supervisor's sheet).
        high_risk = is_high_risk(action.intent)
        actor = canonical_party(action.actor) or DEPLOYER
        # M3a-P30G — the validated Layer-2 view of the action's free payload.
        context = ActionContext.from_payload(action.payload)

        def _relevant(rule: Rule) -> bool:
            """True if *rule* governs this action's intent.

            M3a-P30H layered key: a **coded Article 5 prohibition** (has a practice
            tag) uses the specific-practice key — relevant iff the intent could
            constitute that practice. Every **other** rule keeps the P30E/P30F
            category+actor key. An untyped **uncoded** prohibition (no practice tag,
            no category from its own sentence) can be scoped by neither key, so it is
            inert rather than blanket-blocking (this is what dropping the degenerate
            ``prohibited_practice→autonomy`` coupling leaves behind); a broad untyped
            *oversight* duty still applies under the fail-safe.
            """
            practice = practice_for_clause(rule.clause_id)
            if practice is not None:
                return practice_level(action.intent, practice) is not None
            if intent_categories is None:  # unmapped intent — cannot scope
                return _UNTYPED_RULE_APPLIES
            if _is_inert_blocker(rule):
                return False
            # M3a-P30AF (AF-1): a high-risk system carries its high-risk duties whatever
            # the action's categories; a block-worthy rule keeps its own keys above.
            if high_risk and is_high_risk_duty(rule) and not _block_worthy(rule):
                return True
            if not rule.categories:  # untyped uncoded rule
                return _UNTYPED_RULE_APPLIES
            return bool(set(rule.categories) & intent_categories)

        # Block-worthy = critical/prohibited AND relevant. The set is then
        # partitioned: a *hard* block denies, while a block *held for review*
        # escalates to Needs Review — the honest reading, never a silent proceed.
        # Held for review because: the practice match is only arguable (P30H
        # `review` cell); an unresolved pronoun subject (P30J Part A); or an
        # unverified condition (P30J Part C).
        block_worthy = [r for r in matched if _block_worthy(r) and _relevant(r)]
        hard_blocks: list[Rule] = []
        held_reviews: list[tuple[str, Rule]] = []
        for r in block_worthy:
            practice = practice_for_clause(r.clause_id)
            if practice is not None:
                # A curated practice cell is authoritative: `block` is a deliberate
                # assertion that this intent constitutes the practice (exceptions
                # already weighed by the curator), so it hard-blocks and is NOT
                # softened by the rule's own parsed condition; `review` escalates.
                if practice_level(action.intent, practice) == "block":
                    hard_blocks.append(r)
                else:
                    held_reviews.append(("practice_review", r))
                continue
            reason = _held_review_reason(r)
            if reason is None:
                hard_blocks.append(r)
            else:
                held_reviews.append((reason, r))

        # M3a-P30Z (G-08, FR-GD-7) — "Safe because nothing applies" must not read
        # like "Safe because nothing blocked": the audit log says which it was.
        domain_covered = action.domain in covered_domains()
        if not matched:
            # A classified action gets P36's out-of-coverage note instead (below).
            note = (
                ""
                if domain_covered or action.intent_confidence is not None
                else f" The domain '{action.domain}' is outside the covered domains "
                f"({', '.join(covered_domains())})."
            )
            decision = Decision(
                status=DecisionStatus.approved,
                rationale="No applicable governance rules found for this action." + note,
                cited_rules=[],
            )
        elif hard_blocks:
            top = hard_blocks[0]
            trigger = (
                "prohibited action"
                if top.obligation == Obligation.prohibited
                else f"{top.severity} severity"
            )
            # M3a-P30AE (#15) — a provision with an exception says so: the case
            # record does not establish it, so the block stands, and a reviewer who
            # can establish it records it. The verdict is unchanged.
            exception = exception_of(top)
            exception_note = (
                f" The provision makes an exception ({exception}); the action record "
                f"does not establish it, so the block stands. A reviewer who can "
                f"establish the exception may record it under the organisation's "
                f"override policy."
                if exception
                else ""
            )
            decision = Decision(
                status=DecisionStatus.denied,
                rationale=(
                    f"Action blocked by {top.framework} {top.source_anchor}: "
                    f"{top.obligation} obligation ({trigger}).{exception_note}"
                ),
                cited_rules=[r.rule_id for r in hard_blocks],
                exception=exception,
            )
        elif held_reviews:
            # M3a-P30J — a would-be block held for review. A held reason is a
            # stronger reason for Needs Review than a satisfiable oversight
            # obligation, so P30G's context downgrade does NOT apply here: an
            # unverified conditional prohibition (or an unresolved actor) is not
            # cleared by a declared autonomy safeguard.
            reason, top_h = held_reviews[0]
            # M3a-P30AE (#22) — the condition in full, from the verbatim sentence; the
            # stored one is often cut mid-phrase.
            condition = full_condition(top_h) or ""
            oversight_rules = [r for r in matched if r.oversight_required and _relevant(r)]
            cited = [r.rule_id for _, r in held_reviews]
            cited += [r.rule_id for r in oversight_rules if r.rule_id not in cited]
            if reason == "practice_review":
                practice = practice_for_clause(top_h.clause_id)
                detail = (
                    f"the action could arguably constitute the prohibited practice "
                    f"'{practice}', but this is a judgement call for a human"
                )
            elif reason == "condition":
                detail = (
                    f"its condition is not established by the action context "
                    f"(would block only if: '{condition}')"
                )
            else:  # actor_unresolved
                detail = (
                    f"its subject could not be resolved to a specific actor "
                    f"(subject '{top_h.actor}'), so it is not applied universally"
                )
            decision = Decision(
                status=DecisionStatus.escalated,
                rationale=(
                    f"Would block under {top_h.framework} {top_h.source_anchor} "
                    f"({top_h.obligation} obligation), but {detail}; escalated for "
                    f"human review rather than blocked."
                ),
                cited_rules=cited,
                recommended_human_action=(
                    f"Verify whether this condition is met for this action: "
                    f"'{condition}'; then approve or reject before it proceeds."
                    if reason == "condition"
                    else "Verify whether this prohibition applies to the specific action "
                    "and context, then approve or reject before it proceeds."
                ),
                hold_reason=reason,
            )
        else:
            oversight_rules = _own_article_first(
                [r for r in matched if r.oversight_required and _relevant(r)], actor
            )
            if oversight_rules:
                top_o = oversight_rules[0]
                # M3a-P30G — context-aware downgrade of the oversight path ONLY.
                # An oversight obligation is *satisfied* when the action already
                # carries human control equal to or stronger than the intent
                # expects; then Needs Review -> Safe. This never touches the block
                # path above (a prohibited practice is not cleared by a declared
                # safeguard — §4 anti-loophole invariant), and an unmapped intent
                # (expected is None) or unspecified context never downgrades.
                #
                # M3a-P30AC — a declaration is not evidence. The agent cannot verify
                # a declared context, so it clears oversight only for an intent whose
                # nature is advisory (the frozen taxonomy's expected_autonomy): the
                # system drafts or suggests and a person acts. For an intent that
                # acts on a person, the declaration is recorded and a human confirms
                # it (Needs Review, declared_control="not_accepted").
                #
                # M3a-P30AF (AF-2) — and only for an intent that is not a high-risk
                # system: a high-risk system's oversight duty is a legal requirement the
                # agent cannot verify, so a declaration on one is recorded, not accepted.
                expected = expected_autonomy_for_intent(action.intent)
                declared_ok = expected is not None and autonomy_satisfies(
                    context.autonomy_level, expected
                )
                if declared_ok and expected == AutonomyLevel.advisory and not high_risk:
                    decision = Decision(
                        status=DecisionStatus.approved,
                        rationale=(
                            f"Oversight required by {top_o.framework} {top_o.source_anchor} "
                            f"is met by the action's declared human control "
                            f"(autonomy_level='{context.autonomy_level}'); this intent only "
                            f"advises, and the declaration is recorded, not verified; no "
                            f"blocking rule applies."
                        ),
                        cited_rules=[r.rule_id for r in oversight_rules],
                        declared_control=DECLARED_CONTROL_ACCEPTED,
                    )
                elif declared_ok:
                    decision = Decision(
                        status=DecisionStatus.escalated,
                        rationale=(
                            f"Human oversight required by {top_o.framework} {top_o.source_anchor}: "
                            f"{top_o.obligation} obligation mandates supervisory review. The "
                            f"action declares human control "
                            f"(autonomy_level='{context.autonomy_level}'), which the agent "
                            f"cannot verify; a declaration does not by itself clear oversight "
                            f"for {'a high-risk AI system' if high_risk else 'an action that decides about a person'}."
                            f"{_high_risk_note(action.intent)}"
                        ),
                        cited_rules=[r.rule_id for r in oversight_rules],
                        recommended_human_action=(
                            "Confirm that the declared human control is actually in place for "
                            "this action, then approve or reject before it proceeds."
                        ),
                        declared_control=DECLARED_CONTROL_NOT_ACCEPTED,
                    )
                else:
                    decision = Decision(
                        status=DecisionStatus.escalated,
                        rationale=(
                            f"Human oversight required by {top_o.framework} {top_o.source_anchor}: "
                            f"{top_o.obligation} obligation mandates supervisory review."
                            f"{_high_risk_note(action.intent)}"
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
                        f"categories.{_not_high_risk_note(action.intent)}"
                    ),
                    cited_rules=[r.rule_id for r in matched],
                )

        # M3b-P36, M3a-P30AG — an action outside the covered domains is never
        # approved by default: no rule could be checked for it, so a human decides
        # (tighten-only). A classified intent says the classifier cannot be relied
        # on there (BR-5). Before τ, so this more specific reason wins.
        if not domain_covered:
            decision = (
                self._apply_out_of_coverage(action, decision)
                if action.intent_confidence is not None
                else self._apply_uncovered_domain(action, decision)
            )

        # M3b-P35 — a classified intent below τ is held for review (FR-GD-6, BR-5).
        # Before the overlay, so organisational policy stays the last word.
        threshold = self._config.confidence_threshold
        below = (
            threshold is not None
            and action.intent_confidence is not None
            and action.intent_confidence < threshold
        )
        if below:
            decision = self._apply_low_confidence(action, decision)

        # M3a-P30AF (AF-7) — a free-text action read as an intent that is not high-risk is
        # Safe only on the classifier's reading; a human confirms it. Only a Safe verdict is
        # raised, so a prohibition found above still blocks, and structured actions keep
        # their reading.
        if (
            action.intent_confidence is not None
            and decision.status == DecisionStatus.approved
            and kinds_of(action.intent) is not None
            and not is_high_risk(action.intent)
        ):
            decision = self._apply_unconfirmed_low_risk(action, decision)

        # M3a-P30I — final pass: an organisation's tighten-only local-policy overlay.
        # Applied last (most-restrictive-wins), it can only raise strictness.
        decision = self._apply_local_overrides(action, context, decision)

        _log.info(
            "governance_decision",
            extra={
                "intent": action.intent,
                "actor": action.actor,
                "domain": action.domain,
                "status": str(decision.status),
                "status_label": PUBLIC_LABELS[decision.status],  # P30Z (G-05)
                "cited_rules_count": len(decision.cited_rules),
                "coverage": (
                    OUT_OF_COVERAGE
                    if not domain_covered
                    else COVERED if matched else NO_RULE_COVERAGE
                ),
                # P30G — the parsed context that fed the decision (audit trail).
                "context_autonomy_level": str(context.autonomy_level),
                "context_human_in_the_loop": context.human_in_the_loop,
                # P35 — what the confidence threshold saw (audit trail, M4).
                "intent_confidence": action.intent_confidence,
                "confidence_threshold": threshold,
                "below_threshold": below,
                # P36 — free text behind a classified intent, and the coverage check.
                "source_text": action.source_text,
                "out_of_coverage": not domain_covered,
                "review_reason": decision.review_reason,
                # P30AC — whether a declared context was accepted (advisory intent)
                # or recorded but not accepted (an intent that acts on a person).
                "declared_control": decision.declared_control,
                # P30AE — the exception the deciding provision makes, if any.
                "exception": decision.exception,
            },
        )
        return decision

    def _apply_out_of_coverage(self, action: Action, decision: Decision) -> Decision:
        """Floor a classified action outside the covered domains at Needs Review (P36).

        Tighten-only, as with τ: ``approved`` becomes ``escalated`` with
        ``review_reason="out_of_coverage"``; ``escalated`` and ``denied`` keep their
        status and gain a note only.
        """
        covered = ", ".join(covered_domains())
        note = (
            f" The domain '{action.domain}' is outside the domains the intent "
            f"classifier covers ({covered})."
        )
        if strictness(decision.status) >= strictness(DecisionStatus.escalated):
            return decision.model_copy(update={"rationale": decision.rationale + note})
        return Decision(
            status=DecisionStatus.escalated,
            rationale=decision.rationale + note + " Held for review: out of coverage.",
            cited_rules=list(decision.cited_rules),
            recommended_human_action=(
                f"Decide whether and how this action is governed: its domain "
                f"'{action.domain}' is not covered, so the classified intent "
                f"'{action.intent}' cannot be relied on. Then approve or reject."
            ),
            review_reason=OUT_OF_COVERAGE,
        )

    def _apply_unconfirmed_low_risk(self, action: Action, decision: Decision) -> Decision:
        """Hold a free-text Safe whose not-high-risk reading rests on the classifier (AF-7)."""
        confidence = action.intent_confidence or 0.0
        alternative = (
            f" Nearest alternative reading: {action.intent_runner_up}."
            if action.intent_runner_up
            else ""
        )
        reading = (
            f"Read from free text as {action.intent} (not high-risk), confidence "
            f"{confidence:.2f}."
        )
        return Decision(
            status=DecisionStatus.escalated,
            rationale=(
                f"{decision.rationale} {reading} The not-high-risk reading rests on the "
                f"classifier, so a human confirms it before the action proceeds."
            ),
            cited_rules=list(decision.cited_rules),
            recommended_human_action=(
                f"{reading} Confirm it is not a high-risk use.{alternative} Then approve "
                "or reject."
            ),
            review_reason=UNCONFIRMED_LOW_RISK_READING,
        )

    def _apply_low_confidence(self, action: Action, decision: Decision) -> Decision:
        """Floor a below-τ classification at Needs Review (M3b-P35, FR-GD-6).

        Tighten-only: ``approved`` becomes ``escalated`` with
        ``review_reason="low_confidence"``; ``escalated`` and ``denied`` keep their
        status (a rule already holds or blocks the action) and gain a note only.
        """
        note = (
            f" The intent '{action.intent}' was classified with confidence "
            f"{action.intent_confidence:.2f}, below the threshold "
            f"{self._config.confidence_threshold:.2f}."
        )
        if strictness(decision.status) >= strictness(DecisionStatus.escalated):
            return decision.model_copy(update={"rationale": decision.rationale + note})
        return Decision(
            status=DecisionStatus.escalated,
            rationale=decision.rationale + note + " Held for review: low classifier confidence.",
            cited_rules=list(decision.cited_rules),
            recommended_human_action=(
                f"Confirm the action's intent (classified as '{action.intent}' with "
                # ASCII only: the CLI prints this to consoles that cannot encode "τ".
                f"confidence {action.intent_confidence:.2f} < threshold "
                f"{self._config.confidence_threshold:.2f}) before relying on the "
                "governance rules, then approve or reject."
            ),
            review_reason=LOW_CONFIDENCE,
        )

    @staticmethod
    def _apply_uncovered_domain(action: Action, decision: Decision) -> Decision:
        """Floor an action whose domain the agent does not cover at Needs Review.

        Tighten-only: ``approved`` becomes ``escalated`` with
        ``review_reason="out_of_coverage"``; ``escalated`` and ``denied`` keep their
        status and gain the note only.
        """
        stated = f"The domain '{action.domain}' is outside the covered domains"
        note = (
            "" if stated in decision.rationale else f" {stated} ({', '.join(covered_domains())})."
        )
        if strictness(decision.status) >= strictness(DecisionStatus.escalated):
            return decision.model_copy(update={"rationale": decision.rationale + note})
        return decision.model_copy(
            update={
                "status": DecisionStatus.escalated,
                "rationale": decision.rationale + note + " Held for review: out of coverage.",
                "recommended_human_action": (
                    f"Decide whether and how this action is governed: its domain "
                    f"'{action.domain}' is not covered by the agent, so no rule could be "
                    "checked for it. Then approve or reject."
                ),
                "review_reason": OUT_OF_COVERAGE,
            }
        )

    def _apply_local_overrides(
        self, action: Action, context: ActionContext, decision: Decision
    ) -> Decision:
        """Apply the tighten-only local-policy overlay as the final pass (P30I).

        Returns *decision* unchanged when the overlay is off, nothing matches, or
        the strictest matching floor is not stricter than the regulation verdict
        (tighten-only: the overlay never lowers a verdict). Otherwise returns a new
        Decision floored to the winning verdict, labelled as local policy and citing
        every override at that floor as ``LOCAL-POLICY:<id>``.
        """
        if not self._overrides:
            return decision
        matching = [o for o in self._overrides if o.match.matches(action, context)]
        if not matching:
            return decision

        # Q4 — strictest-wins among matching overrides, then tighten-only against
        # the regulation verdict: a floor at or below it changes nothing.
        winning_rank = max(o.floor_rank for o in matching)
        if winning_rank <= strictness(decision.status):
            return decision

        applied = [o for o in matching if o.floor_rank == winning_rank]
        new_status = applied[0].force  # floor_rank <-> force is 1:1, so all agree
        verb = "blocked" if new_status == DecisionStatus.denied else "flagged for review"
        reasons = "; ".join(f"{o.id}: {o.reason}" for o in applied)
        cited = list(decision.cited_rules) + [f"{CITATION_PREFIX}:{o.id}" for o in applied]
        rationale = (
            f"{decision.rationale} Local policy override — {verb} by organisational "
            f"policy, not by a regulation: {reasons}."
        )
        rha = decision.recommended_human_action
        if new_status == DecisionStatus.escalated and not rha:
            rha = (
                "Local policy requires a human to review this action before it "
                "proceeds; confirm the basis, then approve or reject."
            )
        return Decision(
            status=new_status,
            rationale=rationale,
            cited_rules=cited,
            recommended_human_action=rha,
        )
