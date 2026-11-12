"""A structured action may carry a description for the reviewer (M4-P43).

The agent never reads it, so the same action decides the same with or without one.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from governance_api.app import create_app
from governance_api.seed import seed_requests
from governance_api.settings import ApiSettings
from governance_api.store import CaseStore

_TEXT = "The grading system raises a student's final mark from 58 to 64 after re-marking."


@pytest.fixture
def client() -> TestClient:
    settings = ApiSettings(
        database_url="sqlite://", enable_classifier=False, override_policy_path=None
    )
    return TestClient(create_app(settings))


def _body(**extra: Any) -> dict[str, Any]:
    return {
        "intent": "grade_override",
        "actor": "provider",
        "target": "student",
        "domain": "education",
        **extra,
    }


def test_the_description_is_stored_returned_and_exported(client: TestClient) -> None:
    case = client.post("/cases", json=_body(description=_TEXT)).json()
    assert case["description"] == _TEXT
    assert client.get(f"/cases/{case['id']}").json()["description"] == _TEXT
    (row,) = client.get("/audit-events").json()
    assert row["description"] == _TEXT


@pytest.mark.parametrize("context", [{}, {"autonomy_level": "advisory"}])
def test_the_agent_decides_the_same_with_or_without_a_description(
    client: TestClient, context: dict[str, Any]
) -> None:
    plain = client.post("/cases", json=_body(**context)).json()
    described = client.post("/cases", json=_body(description=_TEXT, **context)).json()
    assert described["decision"] == plain["decision"]
    assert described["leading_citation"] == plain["leading_citation"]
    assert described["context"] == plain["context"]
    first = client.get(f"/cases/{plain['id']}/explanation").json()
    second = client.get(f"/cases/{described['id']}/explanation").json()
    assert first == second


def test_no_or_a_blank_description_is_none(client: TestClient) -> None:
    assert client.post("/cases", json=_body()).json()["description"] is None
    assert client.post("/cases", json=_body(description="   ")).json()["description"] is None


def test_an_overlong_description_is_refused(client: TestClient) -> None:
    response = client.post("/cases", json=_body(description="x" * 2001))
    assert response.status_code == 422


def test_every_structured_seed_case_carries_an_example_description() -> None:
    structured = [r for r in seed_requests() if r.intent is not None]
    assert len(structured) == 9
    assert all(r.description and r.description.startswith("Example: ") for r in structured)
    assert all(r.description is None for r in seed_requests() if r.text is not None)


def test_a_store_from_before_the_description_is_refused_with_a_remedy(tmp_path: Path) -> None:
    db = tmp_path / "old.db"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE cases (id INTEGER PRIMARY KEY, created_at TEXT)")
    con.commit()
    con.close()
    with pytest.raises(RuntimeError, match=r"lacks the column\(s\) .*description.*seed it again"):
        CaseStore(f"sqlite:///{db.as_posix()}")
