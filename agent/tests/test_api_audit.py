"""The audit trail and its export (M4-P42).

Every row must carry the chain verdict -> rule -> article -> framework from the case
it belongs to, the export must carry exactly the listed rows, and reading or
exporting must never write to the append-only store.
"""

from __future__ import annotations

import csv
import io
import json
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from governance_api.app import create_app
from governance_api.audit_export import export_stamp
from governance_api.schemas import AUDIT_COLUMNS
from governance_api.settings import ApiSettings

_ROOT = Path(__file__).parent.parent
_STUDIES = {
    (c["intent"], c["context"]): c
    for c in json.loads(
        (_ROOT / "reproducibility" / "case_studies.json").read_text(encoding="utf-8")
    )["cases"]
}

_OVERRIDE_RULE = {
    "id": "emotion-recognition-medical",
    "kind": "legal_exception",
    "match": {"rule_id": "EU-5(f)-0103-R01"},
    "roles": ["supervisor"],
    "exception": "Art. 5(1)(f): where intended for medical or safety reasons",
    "reason": "Seizure monitoring approved by the medical officer.",
}


def _client(tmp_path: Path | None = None) -> TestClient:
    policy = None
    if tmp_path is not None:
        path = tmp_path / "override_policy.json"
        doc = {"policy_version": "1.0.0", "description": "test", "rules": [_OVERRIDE_RULE]}
        path.write_text(json.dumps(doc), encoding="utf-8")
        policy = str(path)
    settings = ApiSettings(
        database_url="sqlite://", enable_classifier=False, override_policy_path=policy
    )
    return TestClient(create_app(settings))


def _create(
    client: TestClient,
    intent: str,
    domain: str = "education",
    actor: str = "provider",
    **context: Any,
) -> int:
    body = {"intent": intent, "actor": actor, "target": "x", "domain": domain, **context}
    response = client.post("/cases", json=body)
    assert response.status_code == 201, response.text
    case_id: int = response.json()["id"]
    return case_id


def _review(client: TestClient, case_id: int, verdict: str, notes: str, reviewer: str) -> None:
    body = {"reviewer_id": reviewer, "verdict": verdict, "notes": notes}
    response = client.post(f"/cases/{case_id}/review", json=body)
    assert response.status_code == 200, response.text


@pytest.fixture
def trail() -> tuple[TestClient, dict[str, int]]:
    client = _client()
    ids = {
        "grade": _create(client, "grade_override"),
        "proctor": _create(client, "proctoring_flag"),
        "diagnosis": _create(
            # since freeze 1.1 the diagnosis study is a deployer's case (Art. 26(8))
            client,
            "diagnostic_suggestion",
            "healthcare",
            "deployer",
            autonomy_level="advisory",
        ),
    }
    _review(client, ids["proctor"], "reject", "Upheld: no exception applies.", "rev-scholar")
    return client, ids


def _rows(client: TestClient, **params: Any) -> list[dict[str, Any]]:
    response = client.get("/audit-events", params=params)
    assert response.status_code == 200, response.text
    rows: list[dict[str, Any]] = response.json()
    return rows


def _store_events(client: TestClient) -> list[dict[str, Any]]:
    events: list[dict[str, Any]] = client.app.state.service._store.audit_events()  # type: ignore[attr-defined]
    return events


def test_every_row_carries_the_chain_from_verdict_to_framework(trail: Any) -> None:
    client, ids = trail
    rows = _rows(client)
    assert [(r["event"], r["case_id"]) for r in rows] == [
        ("review_recorded", ids["proctor"]),
        ("case_created", ids["diagnosis"]),
        ("case_created", ids["proctor"]),
        ("case_created", ids["grade"]),
    ]
    assert all(list(r) == list(AUDIT_COLUMNS) for r in rows)
    by_case = {r["case_id"]: r for r in rows if r["event"] == "case_created"}
    for key, (intent, context) in {
        "grade": ("grade_override", None),
        "proctor": ("proctoring_flag", None),
        "diagnosis": ("diagnostic_suggestion", "advisory"),
    }.items():
        study, row = _STUDIES[(intent, context)], by_case[ids[key]]
        assert row["agent_status_label"] == study["verdict"]
        assert row["deciding_rule_id"] == study["dominant_rule"]
        assert row["deciding_anchor"] == study["dominant_anchor"]
        assert row["deciding_framework"] == "EU_AI_ACT"
        assert row["cited_rules_count"] == study["total_cited"]
        assert row["hold_reason"] == study["hold_reason"]
        assert row["corpus_freeze"] == "corpus-freeze-1.3"
        assert row["reviewer_id"] is None and row["verdict"] is None and row["notes"] is None


def test_the_agent_fields_agree_with_what_case_created_recorded(trail: Any) -> None:
    client, _ = trail
    stored = {e["id"]: e for e in _store_events(client) if e["event"] == "case_created"}
    for row in _rows(client, event="case_created"):
        payload = stored[row["event_id"]]["payload"]
        assert row["agent_status_label"] == payload["status_label"]
        assert row["coverage"] == payload["coverage"]
        assert row["cited_rules_count"] == payload["cited_rules_count"]


def test_every_row_names_the_affected_party_and_every_cited_rule(trail: Any) -> None:
    client, ids = trail
    for row in _rows(client):
        case = client.get(f"/cases/{row['case_id']}").json()
        assert row["target"] == case["target"] == "x"
        assert row["cited_rule_ids"] == case["decision"]["cited_rules"]
        assert len(row["cited_rule_ids"]) == row["cited_rules_count"]
    raw = client.get("/audit-events/export", params={"format": "csv"}).content
    table = list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))))
    grade = next(r for r in table if r["case_id"] == str(ids["grade"]))
    assert (
        grade["cited_rule_ids"].split("; ")
        == client.get(f"/cases/{ids['grade']}").json()["decision"]["cited_rules"]
    )
    assert grade["corpus_freeze"] == "corpus-freeze-1.3"


def test_a_review_row_names_the_reviewer_the_verdict_and_the_notes(trail: Any) -> None:
    client, ids = trail
    (row,) = _rows(client, event="review_recorded")
    assert row["case_id"] == ids["proctor"]
    assert row["agent_status_label"] == "Blocked"
    assert row["deciding_anchor"] == "EU-Art5(1)(f)"
    assert row["reviewer_id"] == "rev-scholar"
    assert row["reviewer_role"] == "domain_reviewer"
    assert row["verdict"] == "reject"
    assert row["agrees_with_agent"] is True
    assert row["override_policy"] is None
    assert row["notes"] == "Upheld: no exception applies."


def test_agreement_is_undefined_for_needs_review_even_in_rows_written_before(
    trail: Any,
) -> None:
    client, ids = trail
    _review(client, ids["grade"], "reject", "Stopped: no details given.", "rev-supervisor")
    store = client.app.state.service._store  # type: ignore[attr-defined]
    # A row as the first definition wrote it: "agrees" stored true for a Needs Review case.
    diagnosis = ids["diagnosis"]
    store.add_review(
        diagnosis,
        "rev-scholar",
        "approve",
        "Old-style row.",
        None,
        {
            "verdict": "approve",
            "agent_status_label": "Needs Review",
            "agrees_with_agent": True,
            "reviewer_role": "domain_reviewer",
            "override_policy": None,
            "override_policy_version": "1.0.0",
        },
    )
    by_case = {r["case_id"]: r for r in _rows(client, event="review_recorded")}
    assert by_case[ids["grade"]]["agrees_with_agent"] is None
    assert by_case[diagnosis]["agrees_with_agent"] is None
    assert by_case[ids["proctor"]]["agrees_with_agent"] is True
    assert client.get(f"/cases/{diagnosis}").json()["review"]["agrees_with_agent"] is None
    stats = client.get("/stats").json()["reviews"]
    assert stats["agreement_rate"] == 1.0
    assert stats["needs_review_decisions"] == {"approve": 1, "reject": 1}
    assert stats["blocked_decisions"] == {"reject": 1, "override": 0}


def test_an_override_row_names_the_policy_rule_that_permitted_it(tmp_path: Path) -> None:
    client = _client(tmp_path)
    case_id = _create(client, "proctoring_flag")
    _review(client, case_id, "override", "Medical exception invoked.", "rev-supervisor")
    (row,) = _rows(client, event="review_recorded")
    assert row["verdict"] == "override"
    assert row["agrees_with_agent"] is False
    assert row["reviewer_role"] == "supervisor"
    assert row["override_policy"] == "OVERRIDE-POLICY:emotion-recognition-medical"
    assert row["override_policy_version"] == "1.0.0"
    assert row["agent_status_label"] == "Blocked"


def test_filters(trail: Any) -> None:
    client, ids = trail
    assert {r["case_id"] for r in _rows(client, case_id=ids["proctor"])} == {ids["proctor"]}
    assert [r["event"] for r in _rows(client, reviewer_id="rev-scholar")] == ["review_recorded"]
    assert _rows(client, reviewer_id="rev-supervisor") == []
    assert [r["case_id"] for r in _rows(client, domain="healthcare")] == [ids["diagnosis"]]
    assert len(_rows(client, event="case_created", domain="education")) == 2
    assert client.get("/audit-events", params={"event": "case_deleted"}).status_code == 422


def test_the_json_export_is_the_listed_rows_with_an_envelope(trail: Any) -> None:
    client, _ = trail
    response = client.get("/audit-events/export", params={"domain": "education"})
    assert response.status_code == 200
    assert re.fullmatch(
        r'attachment; filename="audit-events-\d{8}T\d{6}Z\.json"',
        response.headers["content-disposition"],
    )
    doc = response.json()
    assert list(doc) == ["exported_at", "filters", "count", "columns", "labels", "events"]
    assert doc["labels"] == {"approved": "Safe", "escalated": "Needs Review", "denied": "Blocked"}
    assert "agent_status" not in doc["columns"]
    assert doc["filters"] == {"domain": "education"}
    assert doc["columns"] == list(AUDIT_COLUMNS)
    assert doc["events"] == _rows(client, domain="education")
    assert doc["count"] == 3


def test_the_csv_export_has_the_same_rows_and_columns(trail: Any) -> None:
    client, _ = trail
    response = client.get("/audit-events/export", params={"format": "csv"})
    assert response.status_code == 200
    assert response.headers["content-type"] == "text/csv; charset=utf-8"
    assert response.headers["content-disposition"].endswith('.csv"')
    assert response.content.startswith(b"\xef\xbb\xbf")
    assert "\r" not in response.text
    table = list(csv.reader(io.StringIO(response.content.decode("utf-8-sig"))))
    assert table[0] == list(AUDIT_COLUMNS)
    listed = _rows(client)
    assert len(table) == len(listed) + 1

    def cell(value: Any) -> str:
        if value is None:
            return ""
        if isinstance(value, bool):
            return "true" if value else "false"
        if isinstance(value, list):
            return "; ".join(value)
        return str(value)

    assert table[1:] == [[cell(r[c]) for c in AUDIT_COLUMNS] for r in listed]


@pytest.mark.parametrize(
    "notes",
    ['=HYPERLINK("http://x","y")', "+1+1", "-2+3", "@SUM(A1)", "\tindented"],
)
def test_a_note_cannot_become_a_spreadsheet_formula(notes: str) -> None:
    client = _client()
    case_id = _create(client, "grade_override")
    _review(client, case_id, "approve", notes, "rev-scholar")
    response = client.get(
        "/audit-events/export", params={"format": "csv", "event": "review_recorded"}
    )
    (header, row) = list(csv.reader(io.StringIO(response.content.decode("utf-8-sig"))))
    assert row[header.index("notes")] == f"'{notes}"
    exported = client.get("/audit-events/export", params={"event": "review_recorded"}).json()
    assert exported["events"][0]["notes"] == notes


def test_an_unknown_format_is_refused() -> None:
    assert _client().get("/audit-events/export", params={"format": "xlsx"}).status_code == 422


def test_reading_and_exporting_write_nothing(trail: Any) -> None:
    client, _ = trail
    before = _store_events(client)
    _rows(client)
    client.get("/audit-events/export")
    client.get("/audit-events/export", params={"format": "csv"})
    client.get("/stats")
    assert _store_events(client) == before


def test_an_empty_store_exports_only_the_header() -> None:
    client = _client()
    assert _rows(client) == []
    response = client.get("/audit-events/export", params={"format": "csv"})
    assert response.content.decode("utf-8-sig") == ",".join(AUDIT_COLUMNS) + "\n"
    assert AUDIT_COLUMNS[1] == "timestamp_utc"
    assert client.get("/audit-events/export").json()["count"] == 0


def test_the_export_stamp_is_safe_in_a_file_name() -> None:
    assert export_stamp(datetime(2026, 10, 30, 15, 19, 55, tzinfo=UTC)) == "20261030T151955Z"
    assert re.fullmatch(r"\d{8}T\d{6}Z", export_stamp())
