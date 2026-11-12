"""The organisation's override policy fails closed and grants only what it states (M4-P39)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from governance_api.override_policy import (
    BlockedCase,
    OverridePolicy,
    ReviewerRole,
)
from governance_api.settings import DEFAULT_OVERRIDE_POLICY

_PROCTORING = BlockedCase(
    intent="proctoring_flag",
    domain="education",
    leading_rule_id="EU-5(f)-0103-R01",
    leading_framework="EU_AI_ACT",
)
_OWN = BlockedCase(
    intent="automated_expulsion",
    domain="education",
    leading_rule_id="LOCAL-POLICY:no-automated-expulsion",
    leading_framework="LOCAL_POLICY",
)

_EXCEPTION_RULE: dict[str, Any] = {
    "id": "emotion-recognition-medical",
    "kind": "legal_exception",
    "match": {"rule_id": "EU-5(f)-0103-R01"},
    "roles": ["supervisor"],
    "exception": "Art. 5(1)(f): where intended for medical or safety reasons",
    "reason": "Seizure monitoring in examinations, approved by the medical officer.",
}
_OWN_RULE: dict[str, Any] = {
    "id": "lift-expulsion-floor",
    "kind": "own_block",
    "match": {"local_policy_id": "no-automated-expulsion"},
    "roles": ["supervisor", "domain_reviewer"],
    "reason": "The disciplinary board may lift the institution's own floor.",
}


def _policy(tmp_path: Path, rules: list[Any], **doc: Any) -> OverridePolicy:
    path = tmp_path / "policy.json"
    body = {"policy_version": "1.0.0", "description": "test", "rules": rules, **doc}
    path.write_text(json.dumps(body), encoding="utf-8")
    return OverridePolicy(path)


def test_no_path_means_no_overrides() -> None:
    policy = OverridePolicy()
    assert policy.rules() == []
    refusal = policy.permission(_PROCTORING, ReviewerRole.supervisor)
    assert not refusal.permitted and "No rule" in refusal.reason


def test_the_shipped_policy_grants_only_the_art5_1_f_exception_to_supervisors() -> None:
    # The supervisor's policy (2026-11-07): one permission, the provision's own exception.
    policy = OverridePolicy(DEFAULT_OVERRIDE_POLICY)
    assert policy.policy_version == "1.1.0"
    assert [(r.id, r.kind, r.roles) for r in policy.rules()] == [
        ("emotion-recognition-medical-safety", "legal_exception", [ReviewerRole.supervisor])
    ]
    rules = Path(__file__).parent.parent / "corpus" / "rules" / "rules_enriched.jsonl"
    prohibited = [
        json.loads(line)
        for line in rules.read_text(encoding="utf-8").splitlines()
        if json.loads(line)["obligation"] == "prohibited"
    ]
    assert len(prohibited) > 1
    for rule in prohibited:
        case = BlockedCase(
            intent="proctoring_flag",
            domain="education",
            leading_rule_id=rule["rule_id"],
            leading_framework=rule["framework"],
        )
        overridable = rule["rule_id"] == "EU-5(f)-0103-R01"
        assert policy.permission(case, ReviewerRole.supervisor).permitted is overridable
        assert not policy.permission(case, ReviewerRole.domain_reviewer).permitted


def test_a_legal_exception_permits_only_its_rule_and_roles(tmp_path: Path) -> None:
    policy = _policy(tmp_path, [_EXCEPTION_RULE])
    granted = policy.permission(_PROCTORING, ReviewerRole.supervisor)
    assert granted.permitted and granted.rule_ids == ["emotion-recognition-medical"]
    assert not policy.permission(_PROCTORING, ReviewerRole.domain_reviewer).permitted
    assert not policy.permission(_OWN, ReviewerRole.supervisor).permitted
    anyone = policy.permission(_PROCTORING, None)
    assert anyone.permitted and anyone.reason == "Overridable by: supervisor"


def test_an_own_block_rule_matches_only_its_local_policy(tmp_path: Path) -> None:
    policy = _policy(tmp_path, [_OWN_RULE])
    assert policy.permission(_OWN, ReviewerRole.domain_reviewer).permitted
    assert not policy.permission(_PROCTORING, ReviewerRole.supervisor).permitted
    other = _OWN.model_copy(update={"leading_rule_id": "LOCAL-POLICY:another"})
    assert not policy.permission(other, ReviewerRole.supervisor).permitted


@pytest.mark.parametrize(
    "match, expected",
    [
        ({"framework": "EU_AI_ACT"}, True),
        ({"framework": "CAC_ALGO"}, False),
        ({"intent": "proctoring_flag", "domain": "education"}, True),
        ({"intent": "proctoring_flag", "domain": "healthcare"}, False),
    ],
)
def test_every_stated_field_must_match(
    tmp_path: Path, match: dict[str, str], expected: bool
) -> None:
    policy = _policy(tmp_path, [{**_EXCEPTION_RULE, "match": match}])
    assert policy.permission(_PROCTORING, ReviewerRole.supervisor).permitted is expected


def test_a_disabled_rule_grants_nothing(tmp_path: Path) -> None:
    policy = _policy(tmp_path, [{**_EXCEPTION_RULE, "enabled": False}])
    assert not policy.permission(_PROCTORING, ReviewerRole.supervisor).permitted


@pytest.mark.parametrize(
    "rules",
    [
        [{**_EXCEPTION_RULE, "exception": None}],  # an exception must be stated
        [{k: v for k, v in _EXCEPTION_RULE.items() if k != "exception"}],
        [{**_OWN_RULE, "match": {"intent": "automated_expulsion"}}],  # own_block names its policy
        [{**_OWN_RULE, "exception": "x"}],
        [{**_EXCEPTION_RULE, "match": {}}],  # a global override is forbidden
        [{**_EXCEPTION_RULE, "roles": ["dean"]}],
        [_EXCEPTION_RULE, {**_OWN_RULE, "kind": "anything"}],  # one bad rule drops all
        [_EXCEPTION_RULE, _EXCEPTION_RULE],  # repeated id
    ],
)
def test_an_invalid_policy_warns_and_grants_nothing(tmp_path: Path, rules: list[Any]) -> None:
    with pytest.warns(UserWarning, match="no block can be overridden"):
        policy = _policy(tmp_path, rules)
    assert policy.rules() == []
    assert not policy.permission(_PROCTORING, ReviewerRole.supervisor).permitted


def test_a_missing_or_unreadable_file_warns_and_grants_nothing(tmp_path: Path) -> None:
    with pytest.warns(UserWarning, match="not found"):
        assert OverridePolicy(tmp_path / "absent.json").rules() == []
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    with pytest.warns(UserWarning, match="could not be read"):
        assert OverridePolicy(bad).rules() == []
