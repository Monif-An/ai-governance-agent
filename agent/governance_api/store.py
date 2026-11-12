"""The case store (M4-P39): cases, reviewers, reviews and the audit trail.

Written for SQLite and kept portable (SQLAlchemy Core), so a PostgreSQL URL switches
the backend. ``cases``, ``reviews`` and ``audit_events`` are append-only: the store
has no update or delete path, and on SQLite triggers refuse a raw UPDATE or DELETE.
A case's state is therefore derived, never stored: a reviewer's verdict is a new
row beside the agent's decision and cannot rewrite it.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import (
    DDL,
    JSON,
    Column,
    Float,
    ForeignKey,
    Integer,
    MetaData,
    String,
    Table,
    Text,
    create_engine,
    event,
    inspect,
    select,
)
from sqlalchemy.engine import Engine
from sqlalchemy.pool import StaticPool

APPEND_ONLY_TABLES = ("cases", "reviews", "audit_events")

metadata = MetaData()

cases = Table(
    "cases",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("created_at", String, nullable=False),
    Column("domain", String, nullable=False),
    Column("intent", String, nullable=False),
    Column("actor", String, nullable=False),
    Column("target", String, nullable=False),
    Column("context", JSON, nullable=False),
    # The context as submitted (None for what was not stated), beside the one read.
    Column("submitted_context", JSON, nullable=False),
    Column("source_text", Text),
    # The submitter's own words about a structured action; never read by the agent.
    Column("description", Text),
    Column("intent_confidence", Float),
    Column("status", String, nullable=False),
    Column("status_label", String, nullable=False),
    Column("coverage", String, nullable=False),
    Column("review_reason", String),
    Column("hold_reason", String),
    Column("rationale", Text, nullable=False),
    Column("recommended_human_action", Text),
    Column("cited_rules", JSON, nullable=False),
    # What the reviewer is shown, kept as produced: recomputing it after a config or
    # corpus change would rewrite the record.
    Column("explanation", JSON, nullable=False),
    # The agent's own governance_decision audit record for this decision.
    Column("agent_record", JSON, nullable=False),
    Column("agent_versions", JSON, nullable=False),
)

reviewers = Table(
    "reviewers",
    metadata,
    Column("id", String, primary_key=True),
    Column("name", String, nullable=False),
    Column("role", String, nullable=False),
)

reviews = Table(
    "reviews",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    # One review resolves a case; a second one is refused by the database too.
    Column("case_id", Integer, ForeignKey("cases.id"), nullable=False, unique=True),
    Column("reviewer_id", String, ForeignKey("reviewers.id"), nullable=False),
    Column("verdict", String, nullable=False),
    Column("notes", Text, nullable=False),
    Column("policy_rule_id", String),
    Column("timestamp", String, nullable=False),
)

audit_events = Table(
    "audit_events",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("timestamp", String, nullable=False),
    Column("event", String, nullable=False),
    Column("case_id", Integer, ForeignKey("cases.id"), nullable=False),
    Column("reviewer_id", String, ForeignKey("reviewers.id")),
    Column("payload", JSON, nullable=False),
)

for _name in APPEND_ONLY_TABLES:
    for _op in ("UPDATE", "DELETE"):
        event.listen(
            metadata.tables[_name],
            "after_create",
            DDL(
                f"CREATE TRIGGER {_name}_no_{_op.lower()} BEFORE {_op} ON {_name} "
                f"BEGIN SELECT RAISE(ABORT, '{_name} is append-only'); END"
            ).execute_if(dialect="sqlite"),
        )


def now() -> str:
    """UTC timestamp, ISO 8601."""
    return datetime.now(UTC).isoformat()


def _engine(url: str) -> Engine:
    if not url.startswith("sqlite"):
        return create_engine(url)
    database = url.split("///", 1)[1] if "///" in url else ""
    if database in ("", ":memory:"):
        # One shared in-memory connection, so every thread sees the same database.
        engine = create_engine(
            "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
        )
    else:
        Path(database).parent.mkdir(parents=True, exist_ok=True)
        engine = create_engine(url, connect_args={"check_same_thread": False})

    @event.listens_for(engine, "connect")
    def _foreign_keys(dbapi_connection: Any, _record: Any) -> None:
        dbapi_connection.execute("PRAGMA foreign_keys=ON")

    return engine


class CaseStore:
    """Insert and read cases, reviewers, reviews and audit events; nothing else."""

    def __init__(self, database_url: str) -> None:
        self.engine = _engine(database_url)
        metadata.create_all(self.engine)
        # create_all never adds a column to an existing table: refuse a store from before.
        present = {c["name"] for c in inspect(self.engine).get_columns("cases")}
        missing = sorted({c.name for c in cases.columns} - present)
        if missing:
            raise RuntimeError(
                f"The case store at {database_url} was created by an earlier version and "
                f"lacks the column(s) {', '.join(missing)}. Delete it and seed it again "
                "(python -m governance_api.seed)."
            )

    def ensure_reviewers(self, rows: Iterable[tuple[str, str, str]]) -> None:
        """Add each (id, name, role) reviewer that is not there yet."""
        with self.engine.begin() as conn:
            known: set[str] = set(conn.scalars(select(reviewers.c.id)))
            for rid, name, role in rows:
                if rid not in known:
                    conn.execute(reviewers.insert().values(id=rid, name=name, role=role))

    def reviewer(self, reviewer_id: str) -> dict[str, Any] | None:
        with self.engine.connect() as conn:
            row = conn.execute(select(reviewers).where(reviewers.c.id == reviewer_id)).first()
        return dict(row._mapping) if row else None

    def reviewers(self) -> list[dict[str, Any]]:
        with self.engine.connect() as conn:
            rows = conn.execute(select(reviewers).order_by(reviewers.c.id))
            return [dict(r._mapping) for r in rows]

    def add_case(self, record: dict[str, Any]) -> int:
        """Insert a case and its ``case_created`` audit event in one transaction."""
        with self.engine.begin() as conn:
            key = conn.execute(cases.insert().values(**record)).inserted_primary_key
            assert key is not None
            case_id = int(key[0])
            conn.execute(
                audit_events.insert().values(
                    timestamp=record["created_at"],
                    event="case_created",
                    case_id=case_id,
                    reviewer_id=None,
                    payload={
                        "status": record["status"],
                        "status_label": record["status_label"],
                        "coverage": record["coverage"],
                        "cited_rules_count": len(record["cited_rules"]),
                    },
                )
            )
        return case_id

    def add_review(
        self,
        case_id: int,
        reviewer_id: str,
        verdict: str,
        notes: str,
        policy_rule_id: str | None,
        event_payload: dict[str, Any],
    ) -> None:
        """Insert a review and its ``review_recorded`` audit event in one transaction."""
        stamp = now()
        with self.engine.begin() as conn:
            conn.execute(
                reviews.insert().values(
                    case_id=case_id,
                    reviewer_id=reviewer_id,
                    verdict=verdict,
                    notes=notes,
                    policy_rule_id=policy_rule_id,
                    timestamp=stamp,
                )
            )
            conn.execute(
                audit_events.insert().values(
                    timestamp=stamp,
                    event="review_recorded",
                    case_id=case_id,
                    reviewer_id=reviewer_id,
                    payload=event_payload,
                )
            )

    def add_event(
        self, case_id: int, event_name: str, reviewer_id: str | None, payload: dict[str, Any]
    ) -> None:
        """Append one audit event on its own (a refused review attempt)."""
        with self.engine.begin() as conn:
            conn.execute(
                audit_events.insert().values(
                    timestamp=now(),
                    event=event_name,
                    case_id=case_id,
                    reviewer_id=reviewer_id,
                    payload=payload,
                )
            )

    def case(self, case_id: int) -> dict[str, Any] | None:
        with self.engine.connect() as conn:
            row = conn.execute(select(cases).where(cases.c.id == case_id)).first()
        return dict(row._mapping) if row else None

    def cases(self, status_label: str | None = None, domain: str | None = None) -> list[dict]:
        """Cases newest first, optionally narrowed by decision label and domain."""
        query = select(cases).order_by(cases.c.id.desc())
        if status_label is not None:
            query = query.where(cases.c.status_label == status_label)
        if domain is not None:
            query = query.where(cases.c.domain == domain)
        with self.engine.connect() as conn:
            return [dict(r._mapping) for r in conn.execute(query)]

    def reviews_by_case(self, case_ids: Sequence[int]) -> dict[int, dict[str, Any]]:
        """The review of each listed case that has one."""
        if not case_ids:
            return {}
        query = select(reviews).where(reviews.c.case_id.in_(list(case_ids)))
        with self.engine.connect() as conn:
            return {r.case_id: dict(r._mapping) for r in conn.execute(query)}

    def audit_events(
        self,
        case_id: int | None = None,
        event_name: str | None = None,
        reviewer_id: str | None = None,
    ) -> list[dict[str, Any]]:
        """Audit events in the order they were written, optionally narrowed."""
        query = select(audit_events).order_by(audit_events.c.id)
        if case_id is not None:
            query = query.where(audit_events.c.case_id == case_id)
        if event_name is not None:
            query = query.where(audit_events.c.event == event_name)
        if reviewer_id is not None:
            query = query.where(audit_events.c.reviewer_id == reviewer_id)
        with self.engine.connect() as conn:
            return [dict(r._mapping) for r in conn.execute(query)]
