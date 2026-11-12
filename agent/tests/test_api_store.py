"""The case store is append-only and keeps reviews beside decisions (M4-P39)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from governance_api.store import APPEND_ONLY_TABLES, CaseStore, now


def _record(**overrides: Any) -> dict[str, Any]:
    record: dict[str, Any] = {
        "created_at": now(),
        "domain": "education",
        "intent": "grade_override",
        "actor": "provider",
        "target": "x",
        "context": {"autonomy_level": "unspecified", "human_in_the_loop": False, "safeguards": []},
        "submitted_context": {
            "autonomy_level": None,
            "human_in_the_loop": None,
            "safeguards": None,
        },
        "source_text": None,
        "intent_confidence": None,
        "status": "escalated",
        "status_label": "Needs Review",
        "coverage": "covered",
        "review_reason": None,
        "hold_reason": None,
        "rationale": "r",
        "recommended_human_action": "a",
        "cited_rules": ["EU-14(2)-1074-R01"],
        "explanation": {"citations": []},
        "agent_record": {"coverage": "covered"},
        "agent_versions": {"corpus_freeze": "1.0"},
    }
    record.update(overrides)
    return record


@pytest.fixture
def store() -> CaseStore:
    s = CaseStore("sqlite://")
    s.ensure_reviewers([("rev-a", "A", "supervisor")])
    return s


@pytest.fixture
def reviewed(store: CaseStore) -> CaseStore:
    case_id = store.add_case(_record())
    store.add_review(case_id, "rev-a", "approve", "ok", None, {"verdict": "approve"})
    return store


def test_a_case_and_its_creation_event_are_written_together(store: CaseStore) -> None:
    case_id = store.add_case(_record())
    assert store.case(case_id)["cited_rules"] == ["EU-14(2)-1074-R01"]
    events = store.audit_events(case_id)
    assert [e["event"] for e in events] == ["case_created"]
    assert events[0]["payload"]["status_label"] == "Needs Review"


def test_a_review_is_a_new_row_and_an_event(reviewed: CaseStore) -> None:
    assert reviewed.reviews_by_case([1])[1]["verdict"] == "approve"
    assert [e["event"] for e in reviewed.audit_events()] == ["case_created", "review_recorded"]
    assert reviewed.case(1)["status"] == "escalated"


@pytest.mark.parametrize("table", APPEND_ONLY_TABLES)
@pytest.mark.parametrize("statement", ["UPDATE {t} SET id = id", "DELETE FROM {t}"])
def test_append_only_tables_refuse_update_and_delete(
    reviewed: CaseStore, table: str, statement: str
) -> None:
    with pytest.raises(DBAPIError, match="append-only"):
        with reviewed.engine.begin() as conn:
            conn.execute(text(statement.format(t=table)))


def test_the_store_offers_no_update_or_delete_path() -> None:
    names = [n for n in dir(CaseStore) if not n.startswith("_")]
    assert not [n for n in names if "update" in n or "delete" in n or "remove" in n]


def test_a_second_review_of_a_case_is_refused_by_the_database(reviewed: CaseStore) -> None:
    with pytest.raises(DBAPIError):
        reviewed.add_review(1, "rev-a", "reject", "", None, {})


def test_a_review_needs_a_known_case_and_reviewer(store: CaseStore) -> None:
    store.add_case(_record())
    with pytest.raises(DBAPIError):
        store.add_review(1, "nobody", "approve", "", None, {})
    with pytest.raises(DBAPIError):
        store.add_review(99, "rev-a", "approve", "", None, {})


def test_filters_and_order(store: CaseStore) -> None:
    store.add_case(_record())
    store.add_case(_record(status="denied", status_label="Blocked", domain="healthcare"))
    assert [c["id"] for c in store.cases()] == [2, 1]
    assert [c["id"] for c in store.cases(status_label="Blocked")] == [2]
    assert [c["id"] for c in store.cases(domain="education")] == [1]
    assert store.reviews_by_case([]) == {}
    assert store.case(42) is None


def test_reviewers_are_added_once(store: CaseStore) -> None:
    store.ensure_reviewers([("rev-a", "Changed", "domain_reviewer"), ("rev-b", "B", "supervisor")])
    assert store.reviewers() == [
        {"id": "rev-a", "name": "A", "role": "supervisor"},
        {"id": "rev-b", "name": "B", "role": "supervisor"},
    ]
    assert store.reviewer("rev-b") == {"id": "rev-b", "name": "B", "role": "supervisor"}
    assert store.reviewer("rev-z") is None


def test_a_file_database_persists_across_stores(tmp_path: Path) -> None:
    url = f"sqlite:///{(tmp_path / 'nested' / 'cases.db').as_posix()}"
    CaseStore(url).add_case(_record())
    assert CaseStore(url).case(1) is not None
