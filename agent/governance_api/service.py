"""The agent behind the API (M4-P39): evaluate, persist, review.

One pipeline is built per service, as the CLI builds it: a single ``AgentConfig``
goes to the rule engine, the decision engine and the explainer, so the local-policy
overlay reaches all three. Every case is created by running that pipeline on an
action; no decision is ever written by hand. The coverage marker is the agent's
own: the service reads it from the ``governance_decision`` audit record the
decision engine emits, rather than re-deriving it.
"""

from __future__ import annotations

import json
import logging
import threading
from pathlib import Path
from typing import TYPE_CHECKING, Any

from governance_api.override_policy import BlockedCase, OverridePolicy, ReviewerRole
from governance_api.schemas import (
    ActionRequest,
    AuditEventKind,
    AuditEventOut,
    CaseOut,
    CaseState,
    CitationOut,
    ComplianceOut,
    ContextNoteOut,
    DecisionOut,
    DomainStatsOut,
    OverrideGroundOut,
    OverrideOut,
    PublicLabel,
    ReviewOut,
    ReviewRequest,
    ReviewStatsOut,
    ReviewVerdict,
    StatsOut,
)
from governance_api.settings import ApiSettings
from governance_api.store import CaseStore, now
from src.config import LEGAL_BASIS, AgentConfig
from src.decision_engine import DecisionEngine
from src.explainer import ExplainerModule
from src.logger import AUDIT_LOGGER, get_logger
from src.models import PUBLIC_LABELS, Action, ActionContext, Decision, Explanation
from src.policy_loader import PolicyLoader
from src.rule_engine import RuleEngine

if TYPE_CHECKING:
    from src.action_classifier import ActionClassifier

_PKG_ROOT = Path(__file__).parent.parent

logger = logging.getLogger(__name__)

# The status each refusal is answered with (the app maps the same classes).
_REFUSAL_STATUS: dict[type[Exception], int] = {}

_AUDIT_GAP = (
    "Your attempt was refused. Recording it in the audit trail failed; "
    "please inform the administrator."
)

# The fixed reviewer table of the MVP (no authentication; a stated limitation).
DEFAULT_REVIEWERS: tuple[tuple[str, str, str], ...] = (
    ("rev-supervisor", "Supervisor", ReviewerRole.supervisor),
    ("rev-scholar", "Scholar", ReviewerRole.domain_reviewer),
    ("rev-domain", "Domain reviewer", ReviewerRole.domain_reviewer),
)

ALLOWED_VERDICTS: dict[PublicLabel, tuple[ReviewVerdict, ...]] = {
    PublicLabel.safe: (),
    PublicLabel.needs_review: (ReviewVerdict.approve, ReviewVerdict.reject),
    PublicLabel.blocked: (ReviewVerdict.reject, ReviewVerdict.override),
}

_NOTES_NEEDED: dict[tuple[PublicLabel, ReviewVerdict], str] = {
    (PublicLabel.needs_review, ReviewVerdict.approve): (
        "approving an action whose intent was classified below the confidence threshold "
        "needs notes saying what was checked"
    ),
    (
        PublicLabel.needs_review,
        ReviewVerdict.reject,
    ): "stopping an action needs notes giving the reason",
    (PublicLabel.blocked, ReviewVerdict.reject): "upholding a block needs notes giving the reason",
    (
        PublicLabel.blocked,
        ReviewVerdict.override,
    ): "an override needs notes giving its justification",
}

_CONTRADICTION_NOTES = (
    "the declared context contradicts itself; the notes must say how it was resolved"
)

_LOG_RECORD_KEYS = frozenset(logging.LogRecord("", 0, "", 0, "", None, None).__dict__) | {
    "message",
    "asctime",
}


class NotFoundError(LookupError):
    """A case or reviewer that does not exist."""


class ConflictError(ValueError):
    """A review the case's state does not allow."""


class InvalidReviewError(ValueError):
    """A review that is incomplete (an override without notes)."""


class ForbiddenError(PermissionError):
    """An override the organisation's policy does not permit."""


class UnavailableError(RuntimeError):
    """Free text submitted while the classifier is switched off."""


_REFUSAL_STATUS.update(
    {NotFoundError: 404, ConflictError: 409, InvalidReviewError: 422, ForbiddenError: 403}
)


class _Capture(logging.Handler):
    def __init__(self) -> None:
        super().__init__(level=logging.INFO)
        self.records: list[logging.LogRecord] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.records.append(record)


def _versions(config: AgentConfig, settings: ApiSettings, classifier: bool) -> dict[str, Any]:
    def field(rel: str, key: str) -> Any:
        return json.loads((_PKG_ROOT / "corpus" / rel).read_text(encoding="utf-8"))[key]

    return {
        "corpus_freeze": field("corpus_freeze.json", "version"),
        "taxonomy_version": field("taxonomy/action_intents.json", "taxonomy_version"),
        "matrix_version": field("taxonomy/intent_practices.json", "matrix_version"),
        "practices_version": field("taxonomy/art5_practices.json", "practices_version"),
        "system_kinds_version": field("taxonomy/system_kinds.json", "version"),
        "act_scope_version": field("taxonomy/act_scope.json", "version"),
        "precedence_policy": str(config.precedence_policy),
        "confidence_threshold": config.confidence_threshold,
        "local_overrides": settings.local_overrides_path,
        "classifier": classifier,
        # M3a-P30AF (AF-4): what the verdict was checked against
        "legal_basis": LEGAL_BASIS,
    }


CONTRADICTORY_CONTEXT = "contradictory_declared_context"

# The verdicts on a Safe case that a contradictory declared context sends to a human.
_SAFE_UNDER_REVIEW: tuple[ReviewVerdict, ...] = (ReviewVerdict.approve, ReviewVerdict.reject)


def _context_notes(submitted: dict[str, Any], read: dict[str, Any]) -> list[ContextNoteOut]:
    """Each field the agent read differently from the submission, and why."""
    notes: list[ContextNoteOut] = []
    level, hitl = read.get("autonomy_level"), read.get("human_in_the_loop")
    if submitted.get("autonomy_level") is None and level != "unspecified":
        notes.append(
            ContextNoteOut(
                field="autonomy_level",
                submitted=None,
                read=level,
                kind="inferred",
                reason="a human in the loop implies the autonomy level human_in_the_loop",
            )
        )
    stated = submitted.get("human_in_the_loop")
    if stated != hitl and not (stated is None and hitl is False):
        notes.append(
            ContextNoteOut(
                field="human_in_the_loop",
                submitted=stated,
                read=hitl,
                kind="inferred" if stated is None else "contradicted",
                reason=f"the autonomy level {level} implies a human in the loop",
            )
        )
    return notes


def _allowed(label: PublicLabel, contradicted: bool) -> tuple[ReviewVerdict, ...]:
    """The verdicts a human may give; a contradicted Safe case takes approve / reject."""
    if label == PublicLabel.safe and contradicted:
        return _SAFE_UNDER_REVIEW
    return ALLOWED_VERDICTS[label]


def _notes_required(verdict: ReviewVerdict, below_threshold: bool, contradicted: bool) -> bool:
    """A decision that stops, overrides, resolves a contradiction or approves on an
    uncertain intent says why."""
    if contradicted or verdict != ReviewVerdict.approve:
        return True
    return below_threshold


def _freeze_tag(version: str | None) -> str | None:
    """The corpus freeze as its git tag (e.g. corpus-freeze-1.1)."""
    return f"corpus-freeze-{version}" if version else None


def _agrees(label: str, verdict: str) -> bool | None:
    """Whether the human kept the agent's decision; None where the agent made none."""
    if label == PublicLabel.blocked:
        return verdict != ReviewVerdict.override
    if label == PublicLabel.safe:
        return verdict == ReviewVerdict.approve
    return None


class GovernanceService:
    """Evaluate actions through the real pipeline, store them, record reviews."""

    def __init__(
        self,
        settings: ApiSettings,
        store: CaseStore,
        classifier: ActionClassifier | None = None,
    ) -> None:
        self._settings = settings
        self._store = store
        config = AgentConfig(local_overrides_path=settings.local_overrides_path)
        loader = PolicyLoader()
        self._decider = DecisionEngine(RuleEngine(loader, config), config)
        self._explainer = ExplainerModule(loader, config)
        self._classifier = classifier
        self.override_policy = OverridePolicy(settings.override_policy_path)
        self.versions = _versions(config, settings, classifier is not None)
        # Refused attempts whose audit event could not be written, since start-up.
        self.audit_write_failures = 0
        # The audit capture swaps logger levels, so decisions run one at a time.
        self._lock = threading.Lock()
        store.ensure_reviewers(DEFAULT_REVIEWERS)

    @property
    def classifier_loaded(self) -> bool:
        return self._classifier is not None

    def _action(self, request: ActionRequest) -> Action:
        if request.text is None:
            assert request.intent is not None
            return Action(
                intent=request.intent,
                actor=request.actor,
                target=request.target,
                domain=request.domain,
                payload=request.payload(),
            )
        if self._classifier is None:
            raise UnavailableError("free text needs the classifier, which is switched off")
        return self._classifier.to_action(
            request.text, request.domain, request.actor, request.target, request.payload()
        )

    def _decide(self, action: Action) -> tuple[Decision, Explanation, dict[str, Any]]:
        logger = get_logger(AUDIT_LOGGER)
        capture = _Capture()
        with self._lock:
            # As src.logger.audit_log: INFO reaches the capture, stderr stays quiet.
            streams = [h for h in logger.handlers if h.level == logging.NOTSET]
            level = logger.level
            for stream in streams:
                stream.setLevel(logging.WARNING)
            logger.addHandler(capture)
            logger.setLevel(logging.INFO)
            try:
                decision = self._decider.classify(action)
            finally:
                logger.removeHandler(capture)
                logger.setLevel(level)
                for stream in streams:
                    stream.setLevel(logging.NOTSET)
        records = [r for r in capture.records if r.getMessage() == "governance_decision"]
        record = {
            k: v
            for k, v in records[-1].__dict__.items()
            if k not in _LOG_RECORD_KEYS and not k.startswith("_")
        }
        return decision, self._explainer.explain(decision, action), record

    def create_case(self, request: ActionRequest) -> CaseOut:
        """Run the pipeline on *request* and store the result as a new case."""
        action = self._action(request)
        decision, explanation, record = self._decide(action)
        label = PUBLIC_LABELS[decision.status]
        case_id = self._store.add_case(
            {
                "created_at": now(),
                "domain": action.domain,
                "intent": action.intent,
                "actor": action.actor,
                "target": action.target,
                "context": ActionContext.from_payload(action.payload).model_dump(mode="json"),
                "submitted_context": request.submitted_context(),
                "description": request.description,
                "source_text": action.source_text,
                "intent_confidence": action.intent_confidence,
                "status": str(decision.status),
                "status_label": label,
                "coverage": record["coverage"],
                "review_reason": decision.review_reason,
                "hold_reason": decision.hold_reason,
                "rationale": decision.rationale,
                # The explanation's: it carries one for every Needs Review and Blocked.
                "recommended_human_action": explanation.recommended_human_action,
                "cited_rules": list(decision.cited_rules),
                "explanation": {**explanation.model_dump(mode="json"), "status_label": label},
                "agent_record": json.loads(json.dumps(record, default=str)),
                "agent_versions": self.versions,
            }
        )
        return self.case(case_id)

    @staticmethod
    def _lead(row: dict[str, Any]) -> dict[str, Any]:
        citations = row["explanation"].get("citations") or []
        return citations[0] if citations else {}

    def _blocked_case(self, row: dict[str, Any]) -> BlockedCase:
        lead = self._lead(row)
        return BlockedCase(
            intent=row["intent"],
            domain=row["domain"],
            leading_rule_id=lead.get("rule_id"),
            leading_framework=lead.get("framework"),
        )

    def _out(self, row: dict[str, Any], review: dict[str, Any] | None) -> CaseOut:
        label = PublicLabel(row["status_label"])
        notes = _context_notes(row["submitted_context"], row["context"])
        contradicted = any(n.kind == "contradicted" for n in notes)
        # A contradicted Safe case goes to a human; its decision stays the agent's.
        if label == PublicLabel.safe and not contradicted:
            state = CaseState.not_required
        else:
            state = CaseState.reviewed if review else CaseState.pending
        override = None
        if label == PublicLabel.blocked:
            blocked = self._blocked_case(row)
            permission = self.override_policy.permission(blocked, None)
            grounds = [
                OverrideGroundOut(
                    rule_id=r.id,
                    kind=str(r.kind),
                    roles=[str(role) for role in r.roles],
                    exception=r.exception,
                    reason=r.reason,
                )
                for r in self.override_policy.matching(blocked)
            ]
            override = OverrideOut(**permission.model_dump(), grounds=grounds)
        below = bool(row["agent_record"].get("below_threshold", False))
        allowed = list(_allowed(label, contradicted)) if state == CaseState.pending else []
        lead = self._lead(row)
        return CaseOut(
            id=row["id"],
            created_at=row["created_at"],
            state=state,
            domain=row["domain"],
            intent=row["intent"],
            actor=row["actor"],
            target=row["target"],
            context=row["context"],
            submitted_context=row["submitted_context"],
            context_notes=notes,
            case_review_reason=CONTRADICTORY_CONTEXT if contradicted else None,
            description=row["description"],
            source_text=row["source_text"],
            intent_confidence=row["intent_confidence"],
            below_threshold=bool(row["agent_record"].get("below_threshold", False)),
            decision=DecisionOut(
                status=row["status"],
                status_label=label,
                rationale=row["rationale"],
                cited_rules=row["cited_rules"],
                recommended_human_action=row["recommended_human_action"],
                review_reason=row["review_reason"],
                hold_reason=row["hold_reason"],
                declared_control=row["agent_record"].get("declared_control"),
                exception=row["agent_record"].get("exception"),
                coverage=row["coverage"],
            ),
            leading_citation=(
                CitationOut(
                    rule_id=lead["rule_id"],
                    framework=lead["framework"],
                    source_anchor=lead["source_anchor"],
                )
                if lead
                else None
            ),
            review=(
                ReviewOut(
                    reviewer_id=review["reviewer_id"],
                    verdict=ReviewVerdict(review["verdict"]),
                    notes=review["notes"],
                    policy_rule_id=review["policy_rule_id"],
                    timestamp=review["timestamp"],
                    agrees_with_agent=_agrees(label, review["verdict"]),
                )
                if review
                else None
            ),
            allowed_verdicts=allowed,
            notes_required_for=[v for v in allowed if _notes_required(v, below, contradicted)],
            override=override,
            agent_versions=row["agent_versions"],
        )

    def case(self, case_id: int) -> CaseOut:
        row = self._store.case(case_id)
        if row is None:
            raise NotFoundError(f"case {case_id} not found")
        return self._out(row, self._store.reviews_by_case([case_id]).get(case_id))

    def cases(
        self,
        decision: PublicLabel | None = None,
        domain: str | None = None,
        state: CaseState | None = None,
        rule: str | None = None,
    ) -> list[CaseOut]:
        """Cases newest first; *rule* keeps the cases citing that rule id."""
        rows = self._store.cases(str(decision) if decision else None, domain)
        if rule is not None:
            rows = [r for r in rows if rule in r["cited_rules"]]
        found = self._store.reviews_by_case([r["id"] for r in rows])
        out = [self._out(r, found.get(r["id"])) for r in rows]
        return [c for c in out if state is None or c.state == state]

    def stats(self, domain: str | None = None) -> StatsOut:
        """Counts, shares and oversight compliance over the store (or one domain)."""
        found = self.cases(domain=domain)
        total = len(found)
        labels = [str(label) for label in PublicLabel]

        def share(part: int, whole: int) -> float | None:
            return part / whole if whole else None

        def count_labels(cs: list[CaseOut]) -> dict[str, int]:
            return {lab: sum(c.decision.status_label == lab for c in cs) for lab in labels}

        by_label = count_labels(found)
        by_state = {str(s): sum(c.state == s for c in found) for s in CaseState}
        by_domain: dict[str, DomainStatsOut] = {}
        for d in sorted({c.domain for c in found}):
            in_domain = [c for c in found if c.domain == d]
            by_domain[d] = DomainStatsOut(
                total=len(in_domain),
                by_label=count_labels(in_domain),
                pending=sum(c.state == CaseState.pending for c in in_domain),
            )
        reviewed = [c for c in found if c.review is not None]
        reviews = [c.review for c in reviewed if c.review is not None]

        def decisions(label: PublicLabel) -> dict[str, int]:
            verdicts = [
                str(c.review.verdict)
                for c in reviewed
                if c.review and c.decision.status_label == label
            ]
            kinds = _SAFE_UNDER_REVIEW if label == PublicLabel.safe else ALLOWED_VERDICTS[label]
            return {str(v): verdicts.count(str(v)) for v in kinds}

        blocked_reviews = [r for r in reviews if r.agrees_with_agent is not None]
        ids = {c.id for c in found}
        attempts = [
            e["payload"].get("status")
            for e in self._store.audit_events(event_name=AuditEventKind.review_refused)
            if e["case_id"] in ids
        ]
        refused = {"total": len(attempts)} | {
            str(code): attempts.count(code) for code in sorted({a for a in attempts if a})
        }
        policy_rules: dict[str, int] = {}
        for r in reviews:
            if r.verdict == ReviewVerdict.override and r.policy_rule_id:
                policy_rules[r.policy_rule_id] = policy_rules.get(r.policy_rule_id, 0) + 1
        # Nothing outstanding: Safe (no review required) or already reviewed.
        settled = by_state[CaseState.not_required] + by_state[CaseState.reviewed]
        held: dict[str, int] = {}
        for c in found:
            if c.decision.status_label == PublicLabel.needs_review:
                why = c.decision.review_reason or c.decision.hold_reason or "oversight_duty"
                held[why] = held.get(why, 0) + 1
        return StatsOut(
            total=total,
            by_label=by_label,
            by_state=by_state,
            by_domain=by_domain,
            flagged_share=share(total - by_label[PublicLabel.safe], total),
            blocked_share=share(by_label[PublicLabel.blocked], total),
            oversight_compliance=ComplianceOut(
                value=share(settled, total), numerator=settled, denominator=total
            ),
            needs_review_by_reason=dict(sorted(held.items())),
            reviews=ReviewStatsOut(
                total=len(reviews),
                by_verdict={str(v): sum(r.verdict == v for r in reviews) for v in ReviewVerdict},
                agreement_rate=share(
                    sum(bool(r.agrees_with_agent) for r in blocked_reviews), len(blocked_reviews)
                ),
                needs_review_decisions=decisions(PublicLabel.needs_review),
                blocked_decisions=decisions(PublicLabel.blocked),
                safe_decisions=decisions(PublicLabel.safe),
                refused=refused,
                overrides=sum(r.verdict == ReviewVerdict.override for r in reviews),
                override_policy_rules=policy_rules,
            ),
        )

    def audit_trail(
        self,
        event: AuditEventKind | None = None,
        case_id: int | None = None,
        reviewer_id: str | None = None,
        domain: str | None = None,
    ) -> list[AuditEventOut]:
        """The audit events newest first, each joined with its case and review.

        Nothing is written: the join adds the case's fields (immutable) and its one
        review, so the chain verdict -> rule -> article -> framework is in every row.
        """
        events = self._store.audit_events(
            case_id=case_id,
            event_name=str(event) if event else None,
            reviewer_id=reviewer_id,
        )
        case_rows = {row["id"]: row for row in self._store.cases(domain=domain)}
        found = self._store.reviews_by_case(list(case_rows))
        trail: list[AuditEventOut] = []
        for e in reversed(events):
            row = case_rows.get(e["case_id"])
            if row is None:
                continue
            payload = e["payload"]
            lead = self._lead(row)
            review = found.get(row["id"]) if e["event"] == AuditEventKind.review_recorded else None
            refused = e["event"] == AuditEventKind.review_refused
            contradicted = any(
                n.kind == "contradicted"
                for n in _context_notes(row["submitted_context"], row["context"])
            )
            trail.append(
                AuditEventOut(
                    event_id=e["id"],
                    timestamp_utc=e["timestamp"],
                    event=AuditEventKind(e["event"]),
                    case_id=row["id"],
                    domain=row["domain"],
                    intent=row["intent"],
                    actor=row["actor"],
                    target=row["target"],
                    description=row["description"],
                    agent_status_label=PublicLabel(row["status_label"]),
                    coverage=row["coverage"],
                    submitted_autonomy_level=row["submitted_context"].get("autonomy_level"),
                    submitted_human_in_the_loop=row["submitted_context"].get("human_in_the_loop"),
                    read_autonomy_level=row["context"].get("autonomy_level"),
                    read_human_in_the_loop=row["context"].get("human_in_the_loop"),
                    context_contradiction=contradicted,
                    case_review_reason=CONTRADICTORY_CONTEXT if contradicted else None,
                    review_reason=row["review_reason"],
                    hold_reason=row["hold_reason"],
                    declared_control=row["agent_record"].get("declared_control"),
                    exception=row["agent_record"].get("exception"),
                    cited_rules_count=len(row["cited_rules"]),
                    cited_rule_ids=list(row["cited_rules"]),
                    deciding_rule_id=lead.get("rule_id"),
                    deciding_anchor=lead.get("source_anchor"),
                    deciding_framework=lead.get("framework"),
                    reviewer_id=e["reviewer_id"],
                    reviewer_role=payload.get("reviewer_role"),
                    verdict=payload.get("verdict"),
                    agrees_with_agent=(
                        _agrees(row["status_label"], payload["verdict"])
                        if e["event"] == AuditEventKind.review_recorded
                        else None
                    ),
                    refusal_status=payload.get("status") if refused else None,
                    refusal_reason=payload.get("reason") if refused else None,
                    override_policy=payload.get("override_policy"),
                    override_policy_version=payload.get("override_policy_version"),
                    notes=(
                        review["notes"] if review else (payload.get("notes") if refused else None)
                    ),
                    corpus_freeze=_freeze_tag(row["agent_versions"].get("corpus_freeze")),
                )
            )
        return trail

    def explanation(self, case_id: int) -> dict[str, Any]:
        row = self._store.case(case_id)
        if row is None:
            raise NotFoundError(f"case {case_id} not found")
        explanation: dict[str, Any] = row["explanation"]
        # A snapshot stored before the agent named declared control or an exception
        # lacks the key; report it as null rather than rewrite the stored record.
        return {"declared_control": None, "exception": None, **explanation}

    def reviewers(self) -> list[dict[str, Any]]:
        return self._store.reviewers()

    def review(self, case_id: int, request: ReviewRequest) -> CaseOut:
        """Record a reviewer's verdict beside the agent's decision; never change it.

        A refused attempt on an existing case is itself recorded (review_refused). The
        refusal holds whatever happens to that record; an accepted review that cannot
        be written does not take effect and fails loudly.
        """
        row = self._store.case(case_id)
        if row is None:
            raise NotFoundError(f"case {case_id} not found")
        reviewer = self._store.reviewer(request.reviewer_id)
        try:
            return self._review(case_id, row, reviewer, request)
        except tuple(_REFUSAL_STATUS) as refusal:
            raise self._refused(case_id, reviewer, request, refusal) from None

    def _refused(
        self,
        case_id: int,
        reviewer: dict[str, Any] | None,
        request: ReviewRequest,
        refusal: Exception,
    ) -> Exception:
        """Record the refused attempt; return the refusal to raise (unchanged if recorded)."""
        payload = {
            "verdict": str(request.verdict),
            "notes": request.notes,
            "reviewer_role": reviewer["role"] if reviewer else None,
            "reviewer_id_given": request.reviewer_id,
            "status": _REFUSAL_STATUS[type(refusal)],
            "reason": str(refusal),
        }
        try:
            self._store.add_event(
                case_id,
                AuditEventKind.review_refused,
                reviewer["id"] if reviewer else None,
                payload,
            )
        except Exception:
            # The refusal still holds; the gap is logged, counted and told to the reviewer.
            self.audit_write_failures += 1
            logger.error(
                "audit write failed for a refused review of case %s", case_id, exc_info=True
            )
            reason = str(refusal).rstrip(".")
            return type(refusal)(f"{reason}. {_AUDIT_GAP}")
        return refusal

    def _review(
        self,
        case_id: int,
        row: dict[str, Any],
        reviewer: dict[str, Any] | None,
        request: ReviewRequest,
    ) -> CaseOut:
        if reviewer is None:
            raise NotFoundError(f"reviewer '{request.reviewer_id}' not found")
        label = PublicLabel(row["status_label"])
        contradicted = any(
            n.kind == "contradicted"
            for n in _context_notes(row["submitted_context"], row["context"])
        )
        allowed = _allowed(label, contradicted)
        if not allowed:
            raise ConflictError("a Safe case is not reviewed")
        if self._store.reviews_by_case([case_id]):
            raise ConflictError(f"case {case_id} has already been reviewed")
        if request.verdict not in allowed:
            hint = "; use 'override'" if request.verdict == ReviewVerdict.approve else ""
            raise ConflictError(f"'{request.verdict}' is not a verdict for a {label} case{hint}")
        below = bool(row["agent_record"].get("below_threshold", False))
        if _notes_required(request.verdict, below, contradicted) and not request.notes.strip():
            raise InvalidReviewError(
                _CONTRADICTION_NOTES if contradicted else _NOTES_NEEDED[(label, request.verdict)]
            )
        policy_rule_id = None
        if request.verdict == ReviewVerdict.override:
            permission = self.override_policy.permission(
                self._blocked_case(row), ReviewerRole(reviewer["role"])
            )
            if not permission.permitted:
                raise ForbiddenError(permission.reason)
            policy_rule_id = permission.rule_ids[0]
        self._store.add_review(
            case_id,
            reviewer["id"],
            str(request.verdict),
            request.notes,
            policy_rule_id,
            {
                "verdict": str(request.verdict),
                "agent_status_label": label,
                "agrees_with_agent": _agrees(label, request.verdict),
                "reviewer_role": reviewer["role"],
                "override_policy": f"OVERRIDE-POLICY:{policy_rule_id}" if policy_rule_id else None,
                "override_policy_version": self.override_policy.policy_version or None,
            },
        )
        return self.case(case_id)
