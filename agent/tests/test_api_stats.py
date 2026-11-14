"""The statistics endpoint (M4-P42): every figure must be computable from the store.

The independent check reads the store's tables with plain SQL, so a figure the API
reports cannot drift from what is recorded.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from governance_api.app import create_app
from governance_api.schemas import OVERSIGHT_COMPLIANCE_DEFINITION
from governance_api.settings import ApiSettings
from src.intents import intent_spec

_LABELS = ("Safe", "Needs Review", "Blocked")

_OVERRIDE_RULE = {
    "id": "emotion-recognition-medical",
    "kind": "legal_exception",
    "match": {"rule_id": "EU-5(f)-0103-R01"},
    "roles": ["supervisor"],
    "exception": "Art. 5(1)(f): where intended for medical or safety reasons",
    "reason": "Seizure monitoring approved by the medical officer.",
}


def _client(tmp_path: Path, policy: bool = False) -> tuple[TestClient, Path]:
    db = tmp_path / "cases.db"
    policy_path = None
    if policy:
        policy_path = tmp_path / "override_policy.json"
        doc = {"policy_version": "1.0.0", "description": "test", "rules": [_OVERRIDE_RULE]}
        policy_path.write_text(json.dumps(doc), encoding="utf-8")
    settings = ApiSettings(
        database_url=f"sqlite:///{db.as_posix()}",
        enable_classifier=False,
        override_policy_path=str(policy_path) if policy_path else None,
    )
    return TestClient(create_app(settings)), db


def _create(client: TestClient, intent: str, domain: str | None = None, **context: Any) -> int:
    spec = intent_spec(intent)
    domain = domain or (spec.domain if spec else "education")
    body = {"intent": intent, "actor": "provider", "target": "x", "domain": domain, **context}
    response = client.post("/cases", json=body)
    assert response.status_code == 201, response.text
    case_id: int = response.json()["id"]
    return case_id


def _review(
    client: TestClient, case_id: int, verdict: str, reviewer: str = "rev-supervisor"
) -> None:
    body = {"reviewer_id": reviewer, "verdict": verdict, "notes": "Checked."}
    response = client.post(f"/cases/{case_id}/review", json=body)
    assert response.status_code == 200, response.text


def _store_figures(db: Path, domain: str | None = None) -> dict[str, Any]:
    """The same figures, recomputed from the raw tables with SQL only."""
    con = sqlite3.connect(db)
    where, args = ("WHERE c.domain = ?", (domain,)) if domain else ("", ())
    rows = con.execute(
        f"SELECT c.status_label, r.verdict, r.policy_rule_id, "
        f"json_extract(c.submitted_context, '$.human_in_the_loop'), "
        f"json_extract(c.context, '$.human_in_the_loop') FROM cases c "
        f"LEFT JOIN reviews r ON r.case_id = c.id {where}",
        args,
    ).fetchall()
    con.close()
    # A stated human_in_the_loop the agent read otherwise is a contradiction; it sends
    # a Safe case to a human (the label stays Safe).
    queued = [
        (label, verdict, rule)
        for label, verdict, rule, stated, read in rows
        if label != "Safe" or (stated is not None and stated != read)
    ]
    rows = [(label, verdict, rule) for label, verdict, rule, _, _ in rows]
    total = len(rows)
    by_label = {lab: sum(1 for label, _, _ in rows if label == lab) for lab in _LABELS}
    reviewed = sum(1 for _, verdict, _ in queued if verdict is not None)
    pending = sum(1 for _, verdict, _ in queued if verdict is None)
    not_required = total - len(queued)
    verdicts = [verdict for _, verdict, _ in rows if verdict is not None]
    overrides = [rule for _, verdict, rule in rows if verdict == "override"]
    settled = not_required + reviewed
    decided = [
        (label, verdict) for label, verdict, _ in rows if label != "Needs Review" and verdict
    ]
    return {
        "total": total,
        "by_label": by_label,
        "by_state": {"not_required": not_required, "pending": pending, "reviewed": reviewed},
        "flagged_share": (total - by_label["Safe"]) / total if total else None,
        "blocked_share": by_label["Blocked"] / total if total else None,
        "compliance": (settled / total if total else None, settled, total),
        "reviews": len(verdicts),
        "overrides": len(overrides),
        # Agreement is defined only where the agent decided: Blocked (uphold) and Safe
        # under review (approve).
        "agreement_rate": (
            sum(
                1
                for label, verdict in decided
                if (label, verdict) in {("Blocked", "reject"), ("Safe", "approve")}
            )
            / len(decided)
            if decided
            else None
        ),
        "safe_decisions": {
            v: sum(1 for label, verdict, _ in rows if label == "Safe" and verdict == v)
            for v in ("approve", "reject")
        },
        "needs_review_decisions": {
            v: sum(1 for label, verdict, _ in rows if label == "Needs Review" and verdict == v)
            for v in ("approve", "reject")
        },
        "blocked_decisions": {
            v: sum(1 for label, verdict, _ in rows if label == "Blocked" and verdict == v)
            for v in ("reject", "override")
        },
        "override_policy_rules": {r: overrides.count(r) for r in set(overrides)},
    }


def _assert_matches_store(
    client: TestClient, db: Path, domain: str | None = None
) -> dict[str, Any]:
    params = {"domain": domain} if domain else {}
    stats: dict[str, Any] = client.get("/stats", params=params).json()
    expected = _store_figures(db, domain)
    assert stats["total"] == expected["total"]
    assert stats["by_label"] == expected["by_label"]
    assert stats["by_state"] == expected["by_state"]
    assert stats["flagged_share"] == expected["flagged_share"]
    assert stats["blocked_share"] == expected["blocked_share"]
    compliance = stats["oversight_compliance"]
    assert (compliance["value"], compliance["numerator"], compliance["denominator"]) == expected[
        "compliance"
    ]
    assert stats["reviews"]["total"] == expected["reviews"]
    assert stats["reviews"]["overrides"] == expected["overrides"]
    assert stats["reviews"]["agreement_rate"] == expected["agreement_rate"]
    assert stats["reviews"]["needs_review_decisions"] == expected["needs_review_decisions"]
    assert stats["reviews"]["blocked_decisions"] == expected["blocked_decisions"]
    assert stats["reviews"]["safe_decisions"] == expected["safe_decisions"]
    assert stats["reviews"]["override_policy_rules"] == expected["override_policy_rules"]
    return stats


def test_an_empty_store_has_no_shares(tmp_path: Path) -> None:
    client, db = _client(tmp_path)
    stats = _assert_matches_store(client, db)
    assert stats["total"] == 0
    assert stats["by_label"] == {"Safe": 0, "Needs Review": 0, "Blocked": 0}
    assert stats["by_domain"] == {}
    assert stats["flagged_share"] is None and stats["blocked_share"] is None
    assert stats["oversight_compliance"] == {
        "value": None,
        "numerator": 0,
        "denominator": 0,
        "definition": OVERSIGHT_COMPLIANCE_DEFINITION,
    }
    assert stats["reviews"] == {
        "total": 0,
        "by_verdict": {"approve": 0, "reject": 0, "override": 0},
        "agreement_rate": None,
        "overrides": 0,
        "override_policy_rules": {},
        "needs_review_decisions": {"approve": 0, "reject": 0},
        "blocked_decisions": {"reject": 0, "override": 0},
        "safe_decisions": {"approve": 0, "reject": 0},
        "refused": {"total": 0},
    }


def test_oversight_compliance_counts_the_human_decisions_taken(tmp_path: Path) -> None:
    client, db = _client(tmp_path, policy=True)
    safe = _create(client, "clinical_documentation", autonomy_level="advisory")
    review = _create(client, "grade_override")
    blocked = _create(client, "proctoring_flag")
    _create(client, "diagnostic_suggestion", "healthcare", autonomy_level="advisory")
    assert safe and review and blocked

    stats = _assert_matches_store(client, db)
    assert stats["by_label"] == {"Safe": 1, "Needs Review": 2, "Blocked": 1}
    assert stats["oversight_compliance"]["numerator"] == 1
    assert stats["oversight_compliance"]["value"] == 0.25
    assert stats["flagged_share"] == 0.75 and stats["blocked_share"] == 0.25

    _review(client, review, "approve", reviewer="rev-scholar")
    stats = _assert_matches_store(client, db)
    assert stats["oversight_compliance"]["value"] == 0.5
    # The agent decided nothing to agree with on a Needs Review case.
    assert stats["reviews"]["agreement_rate"] is None
    assert stats["reviews"]["needs_review_decisions"] == {"approve": 1, "reject": 0}

    # An authorised override settles the case (the decision was taken) and is counted apart.
    _review(client, blocked, "override")
    stats = _assert_matches_store(client, db)
    assert stats["oversight_compliance"]["value"] == 0.75
    assert stats["reviews"]["by_verdict"] == {"approve": 1, "reject": 0, "override": 1}
    assert stats["reviews"]["overrides"] == 1
    assert stats["reviews"]["agreement_rate"] == 0.0
    assert stats["reviews"]["blocked_decisions"] == {"reject": 0, "override": 1}
    assert stats["reviews"]["override_policy_rules"] == {"emotion-recognition-medical": 1}


def test_a_contradicted_safe_case_is_open_until_a_human_decides(tmp_path: Path) -> None:
    client, db = _client(tmp_path)
    contradicted = _create(
        client, "clinical_documentation", autonomy_level="advisory", human_in_the_loop=False
    )
    _create(client, "clinical_documentation", autonomy_level="advisory")
    stats = _assert_matches_store(client, db)
    assert stats["by_label"]["Safe"] == 2
    assert stats["by_state"] == {"not_required": 1, "pending": 1, "reviewed": 0}
    assert stats["oversight_compliance"]["numerator"] == 1
    _review(client, contradicted, "approve")
    stats = _assert_matches_store(client, db)
    assert stats["oversight_compliance"]["numerator"] == 2
    assert stats["reviews"]["safe_decisions"] == {"approve": 1, "reject": 0}


def test_figures_by_domain_and_for_one_domain(tmp_path: Path) -> None:
    client, db = _client(tmp_path)
    _create(client, "grade_override")
    blocked = _create(client, "proctoring_flag")
    _create(client, "diagnostic_suggestion", "healthcare", autonomy_level="advisory")
    _create(client, "clinical_documentation", "healthcare", autonomy_level="advisory")
    _review(client, blocked, "reject")

    stats = _assert_matches_store(client, db)
    assert stats["by_domain"] == {
        "education": {
            "total": 2,
            "by_label": {"Safe": 0, "Needs Review": 1, "Blocked": 1},
            "pending": 1,
        },
        "healthcare": {
            "total": 2,
            "by_label": {"Safe": 1, "Needs Review": 1, "Blocked": 0},
            "pending": 1,
        },
    }
    health = _assert_matches_store(client, db, domain="healthcare")
    assert health["total"] == 2 and list(health["by_domain"]) == ["healthcare"]
    assert health["oversight_compliance"]["value"] == 0.5
    assert _assert_matches_store(client, db, domain="finance")["total"] == 0


@pytest.mark.parametrize("verdict", ["approve", "reject"])
def test_every_review_settles_one_case(tmp_path: Path, verdict: str) -> None:
    client, db = _client(tmp_path)
    ids = [_create(client, "grade_override") for _ in range(3)]
    before = _assert_matches_store(client, db)["oversight_compliance"]["numerator"]
    _review(client, ids[0], verdict)
    after = _assert_matches_store(client, db)["oversight_compliance"]["numerator"]
    assert after == before + 1


def test_needs_review_cases_are_counted_by_why_they_wait(tmp_path: Path) -> None:
    # P30AF (the supervisor's condition 3): held because the law requires oversight, held
    # on a prohibition, or held because the reading is uncertain, each counted apart
    client, _ = _client(tmp_path)
    _create(client, "grade_override")  # oversight duty (Art. 14(2))
    _create(client, "grade_override")
    _create(client, "automated_expulsion", autonomy_level="human_in_the_loop")  # practice
    _create(client, "clinical_documentation")  # Safe: not counted
    stats = client.get("/stats").json()
    assert stats["needs_review_by_reason"] == {"oversight_duty": 2, "practice_review": 1}
    assert sum(stats["needs_review_by_reason"].values()) == stats["by_label"]["Needs Review"]
