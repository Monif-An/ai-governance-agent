"""No development point ids in text a reviewer, a CLI user or the audit log sees (M3a-P30AB).

Rationales, explanation summaries, recommended actions and the CLI help are the
agent's output. Point ids such as P30G or M3b-P36 belong in comments and the
project's records, not in that output. The check runs on the output itself, over
every path the verdict spread exercises, so text assembled from parts is covered
too. Citation sentences are regulation text and are not checked.
"""

from __future__ import annotations

import importlib
import json
import re
import sys
from pathlib import Path

import pytest

from governance_agent.__main__ import main as cli_main
from src.config import AgentConfig
from src.decision_engine import DecisionEngine
from src.explainer import ExplainerModule
from src.models import Action, Decision, DecisionStatus, Explanation
from src.policy_loader import PolicyLoader
from src.rule_engine import RuleEngine
from src.taxonomy import TaxonomyLoader

TAG = re.compile(r"\b(P\d{2}[A-Z]{0,2}|M\d[ab]?-P\d+|G-\d{2}|FR-[A-Z]{2}-\d+|BR-\d+|ADR-\d+)\b")
_OVERLAY = Path(__file__).parent.parent / "corpus" / "policy" / "local_overrides.json"


def _texts(decision: Decision, explanation: Explanation) -> list[str]:
    return [
        t
        for t in (
            decision.rationale,
            decision.recommended_human_action,
            explanation.summary,
            explanation.recommended_human_action,
        )
        if t
    ]


# One transparency duty with no oversight: the frozen corpus never produces the plain
# "rules matched, none block or require oversight" Safe, so this rule set does.
_TRANSPARENCY_ONLY = {
    "rule_id": "EU-4-0001-R01",
    "clause_id": "EU-4-0001",
    "framework": "EU_AI_ACT",
    # Art. 4 governs every AI system (P30AF), so the rule reaches content recommendation
    "source_anchor": "EU-Art4",
    "actor": "provider",
    "obligation": "mandatory",
    "action": "inform",
    "condition": None,
    "sanction": None,
    "confidence": 1.0,
    "raw_sentence": "The provider shall inform users.",
    "category": "transparency",
    "severity": "medium",
    "action_class": "mandate",
    "oversight_required": False,
    "affected_actors": [],
    "applicable_domains": ["general", "high_risk_systems"],
    "ethical_principle": ["transparency"],
}


@pytest.fixture(scope="module")
def outputs(tmp_path_factory: pytest.TempPathFactory) -> list[tuple[str, Decision, Explanation]]:
    tax = TaxonomyLoader()
    loader = PolicyLoader()
    results: list[tuple[str, Decision, Explanation]] = []

    rules = tmp_path_factory.mktemp("corpus") / "rules.jsonl"
    rules.write_text(json.dumps(_TRANSPARENCY_ONLY), encoding="utf-8")
    small = PolicyLoader(rules_path=rules)
    plain = DecisionEngine(RuleEngine(small)).classify(
        Action(intent="content_recommendation", actor="provider", target="x", domain="education")
    )
    results.append(("transparency-only corpus", plain, ExplainerModule(small).explain(plain)))
    # P30AF: the accepted declaration needs an advisory intent that is not high-risk and an
    # oversight duty that governs it; the frozen corpus has none since freeze 1.2
    oversight = tmp_path_factory.mktemp("corpus") / "rules.jsonl"
    oversight.write_text(
        json.dumps(_TRANSPARENCY_ONLY | {"oversight_required": True}), encoding="utf-8"
    )
    with_oversight = PolicyLoader(rules_path=oversight)
    advisory = Action(
        intent="content_recommendation",
        actor="provider",
        target="x",
        domain="education",
        payload={"autonomy_level": "advisory"},
    )
    accepted = DecisionEngine(RuleEngine(with_oversight)).classify(advisory)
    results.append(
        (
            "accepted declaration",
            accepted,
            ExplainerModule(with_oversight).explain(accepted, advisory),
        )
    )
    for overlay in (None, str(_OVERLAY)):
        config = AgentConfig(local_overrides_path=overlay)
        decider = DecisionEngine(RuleEngine(loader, config), config)
        explainer = ExplainerModule(loader, config)

        def run(where: str, action: Action) -> None:
            decision = decider.classify(action)  # noqa: B023 - used at once
            results.append((where, decision, explainer.explain(decision, action)))  # noqa: B023

        for intent in tax.labels():
            spec = tax.get(intent)
            domain = spec.domain if spec is not None else "education"
            expected = tax.expected_autonomy(intent)
            contexts = {
                "none": {},
                "benign": {"autonomy_level": expected.value} if expected is not None else {},
                "risky": {"autonomy_level": "fully_autonomous"},
            }
            for actor in ("provider", "deployer"):
                for name, payload in contexts.items():
                    action = Action(
                        intent=intent, actor=actor, target="x", domain=domain, payload=payload
                    )
                    run(f"{intent}/{actor}/{name}/overlay={bool(overlay)}", action)
        # The classifier's floors: below the threshold, and outside the covered domains.
        run(
            "low_confidence",
            Action(
                # P30AF: an intent that is Safe on its own (feedback is high-risk now)
                intent="content_recommendation",
                actor="provider",
                target="x",
                domain="education",
                payload={"autonomy_level": "advisory"},
                intent_confidence=0.1,
            ),
        )
        # P30AF (AF-7): a free-text action read as a non-high-risk intent is confirmed
        run(
            "unconfirmed_low_risk_reading",
            Action(
                intent="clinical_documentation",
                actor="provider",
                target="x",
                domain="healthcare",
                intent_confidence=0.9,
                intent_runner_up="diagnostic_suggestion",
            ),
        )
        run(
            "out_of_coverage",
            Action(
                intent="admission_screening",
                actor="provider",
                target="x",
                domain="finance",
                intent_confidence=0.9,
            ),
        )
    return results


def test_the_pattern_catches_the_tags_that_were_removed() -> None:
    for old in (
        "rather than blocked (P30H).",
        "no blocking rule applies (P30G context-aware downgrade).",
        "categories (P30E intent-relevant scoping).",
        "policy overlay (P30I).",
        "classifier (M3b-P36)",
        "gap G-08",
    ):
        assert TAG.search(old), old
    for regulation in (
        "EU_AI_ACT EU-Art5(1)(c)",
        "EU-14(2)-1074-R01",
        "NIST-GOVERN1.5",
        "CAC-ALGO-Art16",
    ):
        assert not TAG.search(regulation), regulation


def test_no_decision_text_carries_a_development_tag(
    outputs: list[tuple[str, Decision, Explanation]],
) -> None:
    found = [
        (where, TAG.search(text).group(0), text)  # type: ignore[union-attr]
        for where, decision, explanation in outputs
        for text in _texts(decision, explanation)
        if TAG.search(text)
    ]
    assert found == []


def test_the_check_reaches_every_kind_of_decision_text(
    outputs: list[tuple[str, Decision, Explanation]],
) -> None:
    decisions = [d for _, d, _ in outputs]
    statuses = {d.status for d in decisions}
    holds = {d.hold_reason for d in decisions if d.hold_reason}
    assert statuses == set(DecisionStatus)
    assert {"practice_review", "condition"} <= holds
    # The uncovered-domain floor exists on every branch (M3a-P30AG); the classifier's
    # low-confidence floor only where the classifier does (M3b).
    if "review_reason" in Decision.model_fields:
        reviews = {d.review_reason for d in decisions} - {None}
        classifier = hasattr(importlib.import_module("src.models"), "LOW_CONFIDENCE")
        floors = {"low_confidence", "unconfirmed_low_risk_reading"}
        assert reviews == {"out_of_coverage"} | (floors if classifier else set())
    # Both outcomes of a declared context (P30AC): accepted for an advisory intent,
    # recorded but not accepted for an intent that acts on a person.
    assert {d.declared_control for d in decisions} >= {"accepted", "not_accepted"}
    assert any("is met by the action's declared human control" in d.rationale for d in decisions)
    assert any("does not by itself clear oversight" in d.rationale for d in decisions)
    assert any("none block or require oversight" in d.rationale for d in decisions)
    assert any("LOCAL-POLICY:" in " ".join(d.cited_rules) for d in decisions)


def test_the_cli_help_carries_no_development_tag(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    for argv in (["governance_agent", "--help"], ["governance_agent", "classify", "--help"]):
        monkeypatch.setattr(sys, "argv", argv)
        with pytest.raises(SystemExit):
            cli_main()
        text = capsys.readouterr().out
        assert "--autonomy-level" in text or "classify" in text
        assert not TAG.search(text), TAG.search(text)
