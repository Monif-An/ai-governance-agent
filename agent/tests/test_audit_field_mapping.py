"""docs/AUDIT_FIELD_MAPPING.md must describe the export the API actually produces (M4-P42)."""

from __future__ import annotations

import json
import re
from pathlib import Path

from governance_api.schemas import AUDIT_COLUMNS

_AGENT = Path(__file__).parent.parent
_DOC = (_AGENT.parent / "docs" / "AUDIT_FIELD_MAPPING.md").read_text(encoding="utf-8")


def _section(title: str) -> str:
    start = _DOC.index(f"## {title}")
    end = _DOC.find("\n## ", start + 1)
    return _DOC[start : end if end != -1 else None]


def _record(path: Path, key: str, value: str) -> dict[str, object]:
    for line in path.read_text(encoding="utf-8").splitlines():
        record: dict[str, object] = json.loads(line)
        if record.get(key) == value:
            return record
    raise AssertionError(f"{key}={value} not in {path.name}")


def test_the_column_table_lists_every_export_column_in_order() -> None:
    table = _section("3. Export columns")
    documented = re.findall(r"^\| `([a-z_]+)` \|", table, flags=re.MULTILINE)
    assert documented == list(AUDIT_COLUMNS)


def test_every_path_the_document_names_exists() -> None:
    for rel in re.findall(r"`((?:agent|docs|policies)/[\w./]+\.(?:py|json|jsonl|md))`", _DOC):
        assert (_AGENT.parent / rel).is_file(), rel


def test_the_worked_example_is_true_of_the_corpus() -> None:
    example = _section("4. Worked example")
    rule = _record(
        _AGENT / "corpus" / "rules" / "rules_enriched.jsonl", "rule_id", "EU-5(f)-0103-R01"
    )
    assert (rule["source_anchor"], rule["framework"], rule["clause_id"]) == (
        "EU-Art5(1)(f)",
        "EU_AI_ACT",
        "EU-5(f)-0103",
    )
    assert (rule["obligation"], rule["severity"]) == ("prohibited", "critical")
    clause = _record(_AGENT / "corpus" / "clauses" / "clauses.jsonl", "clause_id", "EU-5(f)-0103")
    assert clause["source_anchor"] == "EU-Art5(1)(f)"
    assert clause["heading"] == "Prohibited AI practices"
    assert "infer emotions" in str(clause["raw_text"])
    for value in ("EU-5(f)-0103-R01", "EU-Art5(1)(f)", "EU_AI_ACT", "EU-5(f)-0103", "**Blocked**"):
        assert value in example
