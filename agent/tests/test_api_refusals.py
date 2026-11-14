"""Refused review attempts are recorded in the audit trail (M4-P44).

The refusal always holds. If its audit event cannot be written, the gap is told to
the reviewer, logged and counted; an accepted review that cannot be written does not
take effect at all.
"""

from __future__ import annotations

import json
import logging
import sqlite3
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from governance_api.app import create_app
from governance_api.settings import ApiSettings
from src.intents import intent_spec

_RULE = {
    "id": "emotion-recognition-medical",
    "kind": "legal_exception",
    "match": {"rule_id": "EU-5(f)-0103-R01"},
    "roles": ["supervisor"],
    "exception": "Art. 5(1)(f): where intended for medical or safety reasons",
    "reason": "State the medical purpose.",
}


@pytest.fixture
def db(tmp_path: Path) -> Path:
    return tmp_path / "cases.db"


@pytest.fixture
def client(tmp_path: Path, db: Path) -> TestClient:
    policy = tmp_path / "policy.json"
    policy.write_text(
        json.dumps({"policy_version": "1.0.0", "description": "t", "rules": [_RULE]}),
        encoding="utf-8",
    )
    settings = ApiSettings(
        database_url=f"sqlite:///{db.as_posix()}",
        enable_classifier=False,
        override_policy_path=str(policy),
    )
    return TestClient(create_app(settings), raise_server_exceptions=False)


def _case(client: TestClient, intent: str, **context: Any) -> dict[str, Any]:
    spec = intent_spec(intent)
    domain = spec.domain if spec else "education"
    body = {"intent": intent, "actor": "provider", "target": "student", "domain": domain}
    case: dict[str, Any] = client.post("/cases", json={**body, **context}).json()
    return case


def _review(
    client: TestClient, case_id: int, verdict: str, notes: str = "", reviewer: str = "rev-scholar"
) -> Any:
    body = {"reviewer_id": reviewer, "verdict": verdict, "notes": notes}
    return client.post(f"/cases/{case_id}/review", json=body)


def _refused(client: TestClient, **params: Any) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = client.get(
        "/audit-events", params={"event": "review_refused", **params}
    ).json()
    return rows


def test_every_kind_of_refusal_leaves_one_event_and_changes_nothing(client: TestClient) -> None:
    safe = _case(client, "clinical_documentation", autonomy_level="advisory")
    review = _case(client, "grade_override")
    blocked = _case(client, "proctoring_flag")
    attempts = [
        (safe["id"], "approve", "", "rev-scholar", 409, "a Safe case is not reviewed"),
        (review["id"], "override", "x", "rev-scholar", 409, "not a verdict"),
        (review["id"], "reject", "", "rev-scholar", 422, "stopping an action needs notes"),
        (
            blocked["id"],
            "override",
            "Emotion data used for a seizure study.",
            "rev-scholar",
            403,
            "domain_reviewer",
        ),
        (blocked["id"], "reject", "Upheld.", "nobody", 404, "reviewer 'nobody' not found"),
    ]
    for case_id, verdict, notes, reviewer, status, reason in attempts:
        before = client.get(f"/cases/{case_id}").json()
        response = _review(client, case_id, verdict, notes, reviewer)
        assert response.status_code == status
        assert reason in response.json()["detail"]
        after = client.get(f"/cases/{case_id}").json()
        assert after == before
    assert _review(client, review["id"], "reject", "Stopped: no details.").status_code == 200
    again = _review(client, review["id"], "approve")
    assert again.status_code == 409 and "already" in again.json()["detail"]

    rows = list(reversed(_refused(client)))
    assert [(r["case_id"], r["verdict"], r["refusal_status"]) for r in rows] == [
        (safe["id"], "approve", 409),
        (review["id"], "override", 409),
        (review["id"], "reject", 422),
        (blocked["id"], "override", 403),
        (blocked["id"], "reject", 404),
        (review["id"], "approve", 409),
    ]
    wrong_role = rows[3]
    assert (
        wrong_role["reviewer_id"] == "rev-scholar"
        and wrong_role["reviewer_role"] == "domain_reviewer"
    )
    assert wrong_role["notes"] == "Emotion data used for a seizure study."
    assert "does not let the role 'domain_reviewer'" in wrong_role["refusal_reason"]
    assert wrong_role["agrees_with_agent"] is None
    unknown = rows[4]
    assert unknown["reviewer_id"] is None and unknown["reviewer_role"] is None


def test_no_event_without_a_case_or_for_a_malformed_request(client: TestClient) -> None:
    review = _case(client, "grade_override")
    assert _review(client, 999, "approve").status_code == 404
    malformed = client.post(
        f"/cases/{review['id']}/review", json={"reviewer_id": "rev-scholar", "verdict": "maybe"}
    )
    assert malformed.status_code == 422
    assert _refused(client) == []


def test_refusals_never_count_as_reviews(client: TestClient, db: Path) -> None:
    review = _case(client, "grade_override")
    blocked = _case(client, "proctoring_flag")
    _review(client, review["id"], "reject")
    _review(client, blocked["id"], "override", "x")
    stats = client.get("/stats").json()
    assert stats["reviews"]["total"] == 0
    assert stats["reviews"]["agreement_rate"] is None
    assert stats["oversight_compliance"]["numerator"] == 0
    assert stats["by_state"]["pending"] == 2
    con = sqlite3.connect(db)
    stored = con.execute(
        "SELECT count(*) FROM audit_events WHERE event = 'review_refused'"
    ).fetchone()[0]
    reviews = con.execute("SELECT count(*) FROM reviews").fetchone()[0]
    con.close()
    assert stats["reviews"]["refused"] == {"total": stored, "403": 1, "422": 1}
    assert reviews == 0


def test_a_refusal_holds_when_its_record_cannot_be_written(
    client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    blocked = _case(client, "proctoring_flag")
    service = client.app.state.service  # type: ignore[attr-defined]

    def broken(*_args: Any, **_kwargs: Any) -> None:
        raise RuntimeError("disk full")

    service._store.add_event = broken
    with caplog.at_level(logging.ERROR, logger="governance_api.service"):
        response = _review(client, blocked["id"], "override", "x")
    assert response.status_code == 403
    assert response.json()["detail"].endswith(
        "Your attempt was refused. Recording it in the audit trail failed; please inform the administrator."
    )
    assert "does not let the role 'domain_reviewer'" in response.json()["detail"]
    assert any(
        "audit write failed" in r.getMessage() and r.levelno == logging.ERROR
        for r in caplog.records
    )
    assert client.get("/health").json()["audit_write_failures"] == 1
    assert client.get(f"/cases/{blocked['id']}").json()["state"] == "pending"


def test_an_accepted_review_that_cannot_be_written_does_not_take_effect(client: TestClient) -> None:
    review = _case(client, "grade_override")
    store = client.app.state.service._store  # type: ignore[attr-defined]
    original = store.add_review

    def unwritable_event(
        case_id: int,
        reviewer_id: str,
        verdict: str,
        notes: str,
        rule: str | None,
        _payload: dict[str, Any],
    ) -> None:
        # The review row is written first; the audit event in the same transaction fails.
        original(case_id, reviewer_id, verdict, notes, rule, {"not json": object()})

    store.add_review = unwritable_event
    response = _review(client, review["id"], "reject", "Stopped: no details.")
    assert response.status_code == 500
    after = client.get(f"/cases/{review['id']}").json()
    assert after["state"] == "pending" and after["review"] is None
    events = client.get("/audit-events", params={"case_id": review["id"]}).json()
    assert [e["event"] for e in events] == ["case_created"]
    assert client.get("/health").json()["audit_write_failures"] == 0
