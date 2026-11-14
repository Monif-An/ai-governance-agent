"""The context as submitted beside the context the agent read (M4-P44).

The agent's input is unchanged, so every decision is the same as before. A stated
value the agent read otherwise is a contradiction: it is flagged, and it sends the
case to a human even when the agent's verdict is Safe. Since the core's declared-
context rule (a declaration clears oversight only for an advisory intent), a Safe
case with a contradicted declaration can only be an advisory intent such as
feedback generation; the walkthrough's grade override declared advisory is Needs
Review by the agent itself.
"""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from governance_api.app import create_app
from governance_api.settings import ApiSettings
from src.intents import intent_spec


@pytest.fixture
def client() -> TestClient:
    settings = ApiSettings(
        database_url="sqlite://", enable_classifier=False, override_policy_path=None
    )
    return TestClient(create_app(settings))


def _case(client: TestClient, intent: str = "grade_override", **context: Any) -> dict[str, Any]:
    spec = intent_spec(intent)
    domain = spec.domain if spec else "education"
    body = {"intent": intent, "actor": "deployer", "target": "student", "domain": domain}
    response = client.post("/cases", json={**body, **context})
    assert response.status_code == 201, response.text
    case: dict[str, Any] = response.json()
    return case


def _same_decision(client: TestClient, a: dict[str, Any], b: dict[str, Any]) -> None:
    assert a["decision"] == b["decision"]
    assert a["context"] == b["context"]
    ea = client.get(f"/cases/{a['id']}/explanation").json()
    eb = client.get(f"/cases/{b['id']}/explanation").json()
    assert ea == eb


@pytest.mark.parametrize(
    "plain, stated",
    [
        ({}, {"human_in_the_loop": False}),
        (
            {"autonomy_level": "advisory"},
            {"autonomy_level": "advisory", "human_in_the_loop": False},
        ),
        (
            {"autonomy_level": "human_in_the_loop"},
            {"autonomy_level": "human_in_the_loop", "human_in_the_loop": False},
        ),
    ],
)
def test_stating_false_changes_nothing_the_agent_decides(
    client: TestClient, plain: dict[str, Any], stated: dict[str, Any]
) -> None:
    _same_decision(client, _case(client, **plain), _case(client, **stated))


def test_the_submitted_context_is_kept_as_stated(client: TestClient) -> None:
    case = _case(
        client, autonomy_level="advisory", human_in_the_loop=False, safeguards=["audit_log"]
    )
    assert case["submitted_context"] == {
        "autonomy_level": "advisory",
        "human_in_the_loop": False,
        "safeguards": ["audit_log"],
    }
    assert case["context"]["human_in_the_loop"] is True
    assert _case(client)["submitted_context"] == {
        "autonomy_level": None,
        "human_in_the_loop": None,
        "safeguards": None,
    }


def test_a_contradicted_safe_case_waits_for_a_human_with_its_verdict_unchanged(
    client: TestClient,
) -> None:
    # Advisory, while the submitter said no human is in the loop (an advisory intent:
    # the only kind a declaration can make Safe).
    claimed = _case(client, "clinical_documentation", autonomy_level="advisory")
    contradicted = _case(
        client, "clinical_documentation", autonomy_level="advisory", human_in_the_loop=False
    )
    _same_decision(client, claimed, contradicted)
    assert contradicted["decision"]["status_label"] == "Safe"
    assert contradicted["decision"]["review_reason"] == claimed["decision"]["review_reason"]
    assert contradicted["context_notes"] == [
        {
            "field": "human_in_the_loop",
            "submitted": False,
            "read": True,
            "kind": "contradicted",
            "reason": "the autonomy level advisory implies a human in the loop",
        }
    ]
    assert contradicted["case_review_reason"] == "contradictory_declared_context"
    assert contradicted["state"] == "pending"
    assert contradicted["allowed_verdicts"] == ["approve", "reject"]
    assert contradicted["notes_required_for"] == ["approve", "reject"]
    queue = [c["id"] for c in client.get("/cases", params={"state": "pending"}).json()]
    assert contradicted["id"] in queue and claimed["id"] not in queue
    # The consistent claim on an advisory intent is Safe and needs no human.
    assert claimed["state"] == "not_required" and claimed["case_review_reason"] is None


def test_a_declaration_does_not_clear_a_grade_override(client: TestClient) -> None:
    # The walkthrough's C-16 and C-2: the agent itself now holds the case for review.
    for context in ({"autonomy_level": "advisory"}, {"autonomy_level": "human_in_the_loop"}):
        case = _case(client, **context)
        assert case["decision"]["status_label"] == "Needs Review"
        assert "does not by itself clear oversight" in case["decision"]["rationale"]
        assert case["state"] == "pending" and case["case_review_reason"] is None
        assert case["allowed_verdicts"] == ["approve", "reject"]


def test_an_inferred_value_is_a_label_only(client: TestClient) -> None:
    advisory = _case(client, autonomy_level="advisory")
    assert [(n["field"], n["kind"]) for n in advisory["context_notes"]] == [
        ("human_in_the_loop", "inferred")
    ]
    flag = _case(client, human_in_the_loop=True)
    assert [(n["field"], n["kind"], n["read"]) for n in flag["context_notes"]] == [
        ("autonomy_level", "inferred", "human_in_the_loop")
    ]
    assert advisory["case_review_reason"] is None and flag["case_review_reason"] is None
    assert _case(client)["context_notes"] == []


def test_reviewing_a_contradicted_safe_case(client: TestClient) -> None:
    approve = _case(
        client, "clinical_documentation", autonomy_level="advisory", human_in_the_loop=False
    )
    stop = _case(
        client, "clinical_documentation", autonomy_level="advisory", human_in_the_loop=False
    )
    body = {"reviewer_id": "rev-scholar", "verdict": "approve", "notes": ""}
    refused = client.post(f"/cases/{approve['id']}/review", json=body)
    assert refused.status_code == 422
    assert "how it was resolved" in refused.json()["detail"]
    done = client.post(
        f"/cases/{approve['id']}/review",
        json={**body, "notes": "Confirmed with the teacher: a human signs off each change."},
    ).json()
    assert done["state"] == "reviewed" and done["review"]["agrees_with_agent"] is True
    assert done["decision"] == approve["decision"]
    stopped = client.post(
        f"/cases/{stop['id']}/review",
        json={
            "reviewer_id": "rev-scholar",
            "verdict": "reject",
            "notes": "No human is in the loop.",
        },
    ).json()
    assert stopped["review"]["agrees_with_agent"] is False
    reviews = client.get("/stats").json()["reviews"]
    assert reviews["safe_decisions"] == {"approve": 1, "reject": 1}
    assert reviews["agreement_rate"] == 0.5


def test_a_contradiction_on_a_case_already_needing_review_is_shown_and_needs_notes(
    client: TestClient,
) -> None:
    case = _case(
        client, "proctoring_flag", autonomy_level="human_in_the_loop", human_in_the_loop=False
    )
    assert case["decision"]["status_label"] == "Blocked"
    assert case["case_review_reason"] == "contradictory_declared_context"
    assert case["notes_required_for"] == ["reject", "override"]


def test_the_trail_carries_both_contexts(client: TestClient) -> None:
    case = _case(client, autonomy_level="advisory", human_in_the_loop=False)
    (row,) = client.get("/audit-events", params={"case_id": case["id"]}).json()
    assert (row["submitted_autonomy_level"], row["submitted_human_in_the_loop"]) == (
        "advisory",
        False,
    )
    assert (row["read_autonomy_level"], row["read_human_in_the_loop"]) == ("advisory", True)
    assert row["context_contradiction"] is True
    assert row["case_review_reason"] == "contradictory_declared_context"


@pytest.mark.parametrize(
    "intent, context, expected",
    [
        ("grade_override", {"autonomy_level": "human_in_the_loop"}, "not_accepted"),
        ("clinical_documentation", {"autonomy_level": "advisory"}, None),
        ("grade_override", {}, None),
    ],
)
def test_declared_control_reaches_the_case_the_snapshot_and_the_export(
    client: TestClient, intent: str, context: dict[str, Any], expected: str | None
) -> None:
    case = _case(client, intent, **context)
    assert case["decision"]["declared_control"] == expected
    snapshot = client.get(f"/cases/{case['id']}/explanation").json()
    assert snapshot["declared_control"] == expected
    (row,) = client.get("/audit-events", params={"case_id": case["id"]}).json()
    assert row["declared_control"] == expected
    export = client.get(
        "/audit-events/export", params={"format": "json", "case_id": case["id"]}
    ).json()
    assert export["events"][0]["declared_control"] == expected
    csv_text = client.get(
        "/audit-events/export", params={"format": "csv", "case_id": case["id"]}
    ).text
    header, values = csv_text.lstrip("﻿").splitlines()[:2]
    column = header.split(",").index("declared_control")
    assert values.split(",")[column] == (expected or "")


def test_an_older_case_reads_declared_control_as_null(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    # A case stored before the agent recorded declared_control: its agent record and
    # snapshot lack the key; it reads as null and nothing is back-filled.
    case = _case(client, "grade_override", autonomy_level="human_in_the_loop")
    store = client.app.state.service._store  # type: ignore[attr-defined]
    read = store.case

    def older(case_id: int) -> dict[str, Any] | None:
        row = read(case_id)
        assert row is not None
        row["agent_record"].pop("declared_control")
        row["explanation"].pop("declared_control")
        row["explanation"].pop("exception")
        return row

    monkeypatch.setattr(store, "case", older)
    assert client.get(f"/cases/{case['id']}").json()["decision"]["declared_control"] is None
    snapshot = client.get(f"/cases/{case['id']}/explanation").json()
    assert snapshot["declared_control"] is None


def test_a_blocks_exception_reaches_the_case_the_snapshot_and_the_export(
    client: TestClient,
) -> None:
    # Art. 5(1)(f): emotion recognition in education is blocked, except for medical or
    # safety reasons, which the record does not establish.
    exception = (
        "where the use of the AI system is intended to be put in place or into the market "
        "for medical or safety reasons"
    )
    blocked = _case(client, "proctoring_flag")
    assert blocked["decision"]["status_label"] == "Blocked"
    assert blocked["decision"]["exception"] == exception
    assert "the block stands" in blocked["decision"]["rationale"]
    assert client.get(f"/cases/{blocked['id']}/explanation").json()["exception"] == exception
    (row,) = client.get("/audit-events", params={"case_id": blocked["id"]}).json()
    assert row["exception"] == exception
    csv_text = client.get(
        "/audit-events/export", params={"format": "csv", "case_id": blocked["id"]}
    ).text
    assert exception in csv_text
    plain = _case(client)
    assert plain["decision"]["exception"] is None
    assert client.get(f"/cases/{plain['id']}/explanation").json()["exception"] is None
