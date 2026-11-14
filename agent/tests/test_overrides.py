"""Tests for the M3a-P30I tighten-only local-policy overlay.

Covers the loader (src/overrides.py) and its integration as the final pass in
DecisionEngine.classify() — off by default, selective, tighten-only, strictest-wins,
and always labelled as local policy rather than a regulation.
"""

from __future__ import annotations

import json
import warnings
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from src.config import AgentConfig
from src.decision_engine import DecisionEngine
from src.explainer import _CATEGORY_ACTIONS, _LOCAL_POLICY_BLOCKED_ACTION, ExplainerModule
from src.models import Action, DecisionStatus
from src.overrides import (
    CITATION_PREFIX,
    LocalPolicyLoader,
    OverrideMatch,
    PolicyOverride,
    strictness,
)
from src.policy_loader import PolicyLoader
from src.rule_engine import RuleEngine

_ROOT = Path(__file__).parent.parent
_SHIPPED = _ROOT / "corpus" / "policy" / "local_overrides.json"
_SCHEMA = _ROOT / "corpus" / "schema" / "local_overrides_schema.json"


def _write(tmp_path: Path, overrides: list[dict], version: str = "1.0.0") -> Path:
    p = tmp_path / "ov.json"
    p.write_text(json.dumps({"policy_version": version, "overrides": overrides}), encoding="utf-8")
    return p


def _config(overrides_path: Path | None) -> AgentConfig:
    return (
        AgentConfig(local_overrides_path=str(overrides_path)) if overrides_path else AgentConfig()
    )


def _engine(overrides_path: Path | None) -> DecisionEngine:
    return DecisionEngine(RuleEngine(PolicyLoader()), _config(overrides_path))


def _explainer(overrides_path: Path | None) -> ExplainerModule:
    return ExplainerModule(PolicyLoader(), _config(overrides_path))


def _lax_schema(tmp_path: Path, force_enum: list[str]) -> Path:
    """A deliberately laxer schema, to prove the loader's own guards still hold.

    The shipped schema already refuses a loosening `force`, so the loader-level
    checks behind it are only reachable if the loader is ever pointed elsewhere —
    which is exactly the defence-in-depth this fixture exercises.
    """
    p = tmp_path / "lax_schema.json"
    p.write_text(
        json.dumps(
            {
                "$schema": "https://json-schema.org/draft/2020-12/schema",
                "type": "object",
                "$defs": {
                    "override": {
                        "type": "object",
                        "required": ["id", "match", "force", "reason"],
                        "properties": {
                            "id": {"type": "string"},
                            "match": {"$ref": "#/$defs/match"},
                            "force": {"enum": force_enum},
                            "reason": {"type": "string"},
                            "enabled": {"type": "boolean"},
                        },
                    },
                    "match": {"type": "object", "minProperties": 1},
                },
            }
        ),
        encoding="utf-8",
    )
    return p


def _action(intent: str, domain: str = "education", actor: str = "teacher", **payload) -> Action:
    return Action(
        intent=intent, actor=actor, target="student", domain=domain, payload=dict(payload)
    )


# --------------------------------------------------------------------------- loader


class TestLoader:
    def test_shipped_overlay_is_schema_valid(self):
        doc = json.loads(_SHIPPED.read_text(encoding="utf-8"))
        schema = json.loads(_SCHEMA.read_text(encoding="utf-8"))
        Draft202012Validator(schema).validate(doc)

    def test_shipped_overlay_loads(self):
        loader = LocalPolicyLoader(_SHIPPED)
        ids = {o.id for o in loader.enabled_overrides()}
        assert {
            "no-automated-expulsion",
            "no-autonomous-healthcare",
            "grade-change-explainability",
        } <= ids
        assert loader.policy_version == "1.0.0"

    def test_missing_file_is_empty_overlay(self, tmp_path):
        loader = LocalPolicyLoader(tmp_path / "does_not_exist.json")
        assert loader.overrides() == []

    def test_disabled_override_excluded_from_enabled(self, tmp_path):
        p = _write(
            tmp_path,
            [
                {
                    "id": "on",
                    "match": {"intent": "grade_override"},
                    "force": "escalated",
                    "reason": "x",
                    "enabled": True,
                },
                {
                    "id": "off",
                    "match": {"intent": "grade_override"},
                    "force": "denied",
                    "reason": "y",
                    "enabled": False,
                },
            ],
        )
        loader = LocalPolicyLoader(p)
        assert len(loader.overrides()) == 2
        assert [o.id for o in loader.enabled_overrides()] == ["on"]

    def test_bad_record_is_warned_and_skipped(self, tmp_path):
        p = _write(
            tmp_path,
            [
                {
                    "id": "good",
                    "match": {"intent": "grade_override"},
                    "force": "escalated",
                    "reason": "ok",
                },
                {"id": "bad-empty-match", "match": {}, "force": "denied", "reason": "no match"},
            ],
        )
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            loader = LocalPolicyLoader(p)
        assert [o.id for o in loader.overrides()] == ["good"]
        assert any("bad-empty-match" in str(w.message) for w in caught)

    def test_force_approved_is_rejected_by_schema(self, tmp_path):
        # Tighten-only at the schema level: `approved` is not a permitted floor.
        p = _write(
            tmp_path,
            [
                {
                    "id": "loosen",
                    "match": {"intent": "grade_override"},
                    "force": "approved",
                    "reason": "should be rejected",
                }
            ],
        )
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            loader = LocalPolicyLoader(p)
        assert loader.overrides() == []
        assert any("loosen" in str(w.message) for w in caught)

    def test_duplicate_id_keeps_first(self, tmp_path):
        p = _write(
            tmp_path,
            [
                {
                    "id": "dup",
                    "match": {"intent": "grade_override"},
                    "force": "escalated",
                    "reason": "first",
                },
                {
                    "id": "dup",
                    "match": {"intent": "grade_override"},
                    "force": "denied",
                    "reason": "second",
                },
            ],
        )
        with warnings.catch_warnings(record=True):
            warnings.simplefilter("always")
            loader = LocalPolicyLoader(p)
        kept = loader.overrides()
        assert len(kept) == 1 and kept[0].reason == "first"


# ------------------------------------------- P30Z (G-17): warn-and-continue, never raise

_GOOD = {"id": "good", "match": {"intent": "grade_override"}, "force": "escalated", "reason": "r"}


def _load_text(tmp_path: Path, text: str, **kwargs: Path) -> tuple[LocalPolicyLoader, list[str]]:
    p = tmp_path / "ov.json"
    p.write_text(text, encoding="utf-8")
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        loader = LocalPolicyLoader(p, **kwargs)
    return loader, [str(w.message) for w in caught]


class TestLoaderNeverRaises:
    @pytest.mark.parametrize(
        "text",
        [
            "{not json",
            json.dumps({"policy_version": "1.0.0", "overrides": "abc"}),
            json.dumps({"policy_version": "1.0.0", "overrides": {"a": 1}}),
            json.dumps(["not", "an", "object"]),
        ],
        ids=["malformed-json", "overrides-string", "overrides-object", "root-not-object"],
    )
    def test_a_malformed_overlay_warns_and_is_off(self, tmp_path, text):
        loader, messages = _load_text(tmp_path, text)
        assert loader.overrides() == []
        assert any("the overlay is OFF" in m for m in messages)

    def test_a_missing_schema_warns_and_is_off(self, tmp_path):
        doc = json.dumps({"policy_version": "1.0.0", "overrides": [_GOOD]})
        loader, messages = _load_text(tmp_path, doc, schema_path=tmp_path / "missing.json")
        assert loader.overrides() == []
        assert any("cannot be validated" in m for m in messages)

    def test_a_record_that_is_not_an_object_is_skipped(self, tmp_path):
        doc = json.dumps({"policy_version": "1.0.0", "overrides": ["abc", _GOOD]})
        loader, messages = _load_text(tmp_path, doc)
        assert [o.id for o in loader.overrides()] == ["good"]
        assert any("<not an object>" in m for m in messages)

    def test_a_root_error_warns_but_keeps_the_valid_floors(self, tmp_path):
        # a typo in policy_version must not silently disarm the organisation's floors
        doc = json.dumps({"policy_version": "not-a-version", "junk": 1, "overrides": [_GOOD]})
        loader, messages = _load_text(tmp_path, doc)
        assert [o.id for o in loader.overrides()] == ["good"]
        document_errors = [m for m in messages if "(schema, document)" in m]
        assert len(document_errors) == 2

    def test_the_shipped_overlay_loads_without_a_warning(self):
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            LocalPolicyLoader(_SHIPPED)
        assert caught == []

    def test_no_path_means_no_overlay(self):
        # F-10: the shipped file is an illustrative example, applied only when named
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            loader = LocalPolicyLoader()
        assert loader.overrides() == [] and caught == []


# ------------------------------------------------------------------- match semantics


class TestMatch:
    def test_single_field_matches(self):
        m = OverrideMatch(intent="grade_override")
        from src.models import ActionContext

        assert m.matches(_action("grade_override"), ActionContext())
        assert not m.matches(_action("attendance_decision"), ActionContext())

    def test_actor_is_matched(self):
        from src.models import ActionContext

        m = OverrideMatch(actor="system")
        assert m.matches(_action("grade_override", actor="system"), ActionContext())
        assert not m.matches(_action("grade_override", actor="teacher"), ActionContext())

    def test_all_stated_fields_must_match(self):
        from src.models import ActionContext, AutonomyLevel

        m = OverrideMatch(domain="healthcare", autonomy_level=AutonomyLevel.fully_autonomous)
        ctx_auto = ActionContext(autonomy_level=AutonomyLevel.fully_autonomous)
        ctx_hitl = ActionContext(autonomy_level=AutonomyLevel.human_in_the_loop)
        assert m.matches(_action("triage_decision", domain="healthcare"), ctx_auto)
        assert not m.matches(_action("triage_decision", domain="healthcare"), ctx_hitl)
        assert not m.matches(_action("triage_decision", domain="education"), ctx_auto)


# --------------------------------------------------------------------- integration


class TestOverlayOff:
    def test_no_config_is_noop(self):
        # The anchor case (an advisory intent declared advisory) is Safe under the
        # regulation; with the overlay OFF it stays Safe.
        eng = _engine(None)
        d = eng.classify(_action("clinical_documentation", "healthcare", autonomy_level="advisory"))
        assert d.status == DecisionStatus.approved
        assert not any(c.startswith(CITATION_PREFIX) for c in d.cited_rules)


class TestTightenOnly:
    def test_safe_anchor_floored_to_review(self, tmp_path):
        # P30I anchor: the regulation says Safe -> local policy floors to Needs Review.
        # (P30AC: a declared grade_override is no longer Safe; P30AF: feedback generation
        # is a high-risk system; P30AH: so is content recommendation when its condition is not
        # stated, so the anchor is clinical documentation, not high-risk.)
        p = _write(
            tmp_path,
            [
                {
                    "id": "content-review",
                    "match": {"intent": "clinical_documentation"},
                    "force": "escalated",
                    "reason": "explainability check",
                }
            ],
        )
        base = _engine(None).classify(
            _action("clinical_documentation", "healthcare", autonomy_level="advisory")
        )
        floored = _engine(p).classify(
            _action("clinical_documentation", "healthcare", autonomy_level="advisory")
        )
        assert base.status == DecisionStatus.approved
        assert floored.status == DecisionStatus.escalated
        assert floored.recommended_human_action  # a human check is requested

    def test_force_block_raises_escalated_to_denied(self, tmp_path):
        # automated_expulsion is escalated under the regulation; force-block -> denied.
        p = _write(
            tmp_path,
            [
                {
                    "id": "no-expulsion",
                    "match": {"intent": "automated_expulsion"},
                    "force": "denied",
                    "reason": "never automated",
                }
            ],
        )
        base = _engine(None).classify(_action("automated_expulsion", actor="system"))
        forced = _engine(p).classify(_action("automated_expulsion", actor="system"))
        assert base.status == DecisionStatus.escalated
        assert forced.status == DecisionStatus.denied

    def test_weaker_floor_never_lowers_a_stricter_verdict(self, tmp_path):
        # proctoring_flag hard-blocks (denied) under the regulation. An 'escalated'
        # floor must NOT lower it — tighten-only.
        p = _write(
            tmp_path,
            [
                {
                    "id": "soften-attempt",
                    "match": {"intent": "proctoring_flag"},
                    "force": "escalated",
                    "reason": "must not lower a block",
                }
            ],
        )
        base = _engine(None).classify(_action("proctoring_flag", actor="system"))
        after = _engine(p).classify(_action("proctoring_flag", actor="system"))
        assert base.status == DecisionStatus.denied
        assert after.status == DecisionStatus.denied
        # nothing was attributed to local policy because nothing changed
        assert not any(c.startswith(CITATION_PREFIX) for c in after.cited_rules)


class TestStrictestWins:
    def test_strictest_of_several_matches_applies(self, tmp_path):
        p = _write(
            tmp_path,
            [
                {
                    "id": "review-floor",
                    "match": {"intent": "grade_override"},
                    "force": "escalated",
                    "reason": "review",
                },
                {
                    "id": "block-floor",
                    "match": {"domain": "healthcare"},
                    "force": "denied",
                    "reason": "block all healthcare",
                },
            ],
        )
        d = _engine(p).classify(
            _action("clinical_documentation", "healthcare", autonomy_level="advisory")
        )
        assert d.status == DecisionStatus.denied
        assert f"{CITATION_PREFIX}:block-floor" in d.cited_rules
        # the weaker matching override is not cited as the winning floor
        assert f"{CITATION_PREFIX}:review-floor" not in d.cited_rules


class TestProvenance:
    def test_forced_verdict_labelled_local_policy_not_regulation(self, tmp_path):
        p = _write(
            tmp_path,
            [
                {
                    "id": "content-review",
                    "match": {"intent": "clinical_documentation"},
                    "force": "escalated",
                    "reason": "explainability check",
                }
            ],
        )
        d = _engine(p).classify(
            _action("clinical_documentation", "healthcare", autonomy_level="advisory")
        )
        assert f"{CITATION_PREFIX}:content-review" in d.cited_rules
        assert "organisational policy, not by a regulation" in d.rationale
        assert "content-review" in d.rationale


class TestStrictnessRank:
    def test_rank_ordering(self):
        assert strictness(DecisionStatus.denied) > strictness(DecisionStatus.escalated)
        assert strictness(DecisionStatus.escalated) > strictness(DecisionStatus.approved)


def test_override_floor_rank_matches_force():
    assert PolicyOverride(
        id="x",
        match=OverrideMatch(intent="grade_override"),
        force=DecisionStatus.denied,
        reason="r",
    ).floor_rank == strictness(DecisionStatus.denied)


# ------------------------------------------- P30I follow-on: the untested guards


class TestLoaderGuardsBehindTheSchema:
    """The loader's own defences, reachable only past a laxer schema (F-8)."""

    def test_loader_refuses_a_loosening_force_even_past_the_schema(self, tmp_path):
        # Tighten-only, defence in depth: the schema is not the only thing stopping
        # `approved` from becoming a floor.
        p = _write(
            tmp_path,
            [
                {
                    "id": "loosen",
                    "match": {"intent": "grade_override"},
                    "force": "approved",
                    "reason": "must be refused by the loader too",
                }
            ],
        )
        lax = _lax_schema(tmp_path, ["denied", "escalated", "approved"])
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            loader = LocalPolicyLoader(p, schema_path=lax)
        assert loader.overrides() == []
        assert any("tighten-only" in str(w.message) for w in caught)

    def test_schema_valid_but_pydantic_invalid_is_warned_and_skipped(self, tmp_path):
        p = _write(
            tmp_path,
            [
                {
                    "id": "not-a-status",
                    "match": {"intent": "grade_override"},
                    "force": "banana",
                    "reason": "no such verdict",
                }
            ],
        )
        lax = _lax_schema(tmp_path, ["denied", "escalated", "banana"])
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            loader = LocalPolicyLoader(p, schema_path=lax)
        assert loader.overrides() == []
        assert any("pydantic" in str(w.message) for w in caught)


class TestConfiguredButMissing:
    def test_missing_configured_overlay_warns_rather_than_failing_open_silently(self, tmp_path):
        # F-5 — a configured overlay that is not there must never be silent: the
        # organisation would be running with its policy floors off, believing they
        # are on. The verdict still falls back to the regulation.
        missing = tmp_path / "typo.json"
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            eng = _engine(missing)
        assert any("not found" in str(w.message) for w in caught)
        d = eng.classify(_action("clinical_documentation", "healthcare", autonomy_level="advisory"))
        assert d.status == DecisionStatus.approved

    def test_absent_default_overlay_stays_silent(self, tmp_path):
        # The documented OFF state — defaulting to no overlay is not an error.
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            LocalPolicyLoader(tmp_path / "unused.json").overrides()
            configured = len(caught)
            DecisionEngine(RuleEngine(PolicyLoader()), AgentConfig())
        assert len(caught) == configured  # the bare engine warned about nothing


class TestSelective:
    def test_unnamed_intent_keeps_its_safe_verdict_under_the_shipped_overlay(self):
        # F-9 — the selectivity the 70/20/10 target depends on: an overlay floors
        # only the cases it names, so a genuinely benign action still reaches Safe.
        a = _action("clinical_documentation", "healthcare", autonomy_level="human_in_the_loop")
        assert _engine(None).classify(a).status == DecisionStatus.approved
        d = _engine(_SHIPPED).classify(a)
        assert d.status == DecisionStatus.approved
        assert not any(c.startswith(CITATION_PREFIX) for c in d.cited_rules)


# ------------------------------------ P30I follow-on: provenance in the Explanation


class TestExplanationProvenance:
    """The Explanation is what a user is shown, so provenance must survive it."""

    def _forced(self, tmp_path, force: str = "escalated"):
        p = _write(
            tmp_path,
            [
                {
                    "id": "content-review",
                    "match": {"intent": "clinical_documentation"},
                    "force": force,
                    "reason": "Explainability review: a human confirms the basis.",
                }
            ],
        )
        d = _engine(p).classify(
            _action("clinical_documentation", "healthcare", autonomy_level="advisory")
        )
        return d, _explainer(p).explain(d)

    def test_local_policy_is_cited_and_leads_the_citations(self, tmp_path):
        _, e = self._forced(tmp_path)
        assert e.citations[0].rule_id == f"{CITATION_PREFIX}:content-review"
        assert e.citations[0].framework == "LOCAL_POLICY"
        assert "Explainability review" in e.citations[0].raw_sentence

    def test_summary_names_local_policy_and_no_framework(self, tmp_path):
        _, e = self._forced(tmp_path)
        assert "organisational policy, not by a regulation" in e.summary
        assert "content-review" in e.summary
        # the regulation that would otherwise have been named as the cause
        assert "EU_AI_ACT" not in e.summary

    def test_total_cited_counts_the_override(self, tmp_path):
        d, e = self._forced(tmp_path)
        assert e.total_cited == len(d.cited_rules)

    def test_recommended_action_is_the_local_policy_one(self, tmp_path):
        d, e = self._forced(tmp_path)
        assert e.recommended_human_action == d.recommended_human_action
        assert e.recommended_human_action not in _CATEGORY_ACTIONS.values()

    def test_force_block_summary_says_blocked_by_organisational_policy(self, tmp_path):
        _, e = self._forced(tmp_path, force="denied")
        assert e.summary.startswith("BLOCKED")
        assert "blocked by organisational policy, not by a regulation" in e.summary

    def test_force_block_recommends_recording_the_refusal(self, tmp_path):
        # P30Z (G-07): the Decision keeps the earlier review's "approve or reject",
        # which is wrong for a block; the explanation names the policy owner instead
        _, e = self._forced(tmp_path, force="denied")
        assert e.recommended_human_action == _LOCAL_POLICY_BLOCKED_ACTION

    def test_provenance_survives_an_explainer_without_the_overlay(self, tmp_path):
        # Defence in depth: even an explainer that was never given the overlay must
        # not silently drop the citation and leave a framework named as the cause.
        p = _write(
            tmp_path,
            [
                {
                    "id": "content-review",
                    "match": {"intent": "clinical_documentation"},
                    "force": "escalated",
                    "reason": "Explainability review.",
                }
            ],
        )
        d = _engine(p).classify(
            _action("clinical_documentation", "healthcare", autonomy_level="advisory")
        )
        e = _explainer(None).explain(d)
        assert e.citations[0].rule_id == f"{CITATION_PREFIX}:content-review"
        assert "organisational policy, not by a regulation" in e.summary

    def test_regulation_driven_escalation_is_unchanged(self, tmp_path):
        # The overlay must not alter how a regulation-driven verdict is explained:
        # no local citation, and the same explanation as with the overlay off.
        a = _action("triage_decision", domain="healthcare", actor="clinician")
        e = _explainer(_SHIPPED).explain(_engine(_SHIPPED).classify(a))
        plain = _explainer(None).explain(_engine(None).classify(a))
        assert not any(c.framework == "LOCAL_POLICY" for c in e.citations)
        assert e == plain
