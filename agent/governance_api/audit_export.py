"""The audit trail as a file (M4-P42): JSON with an envelope, or CSV.

Both carry the same rows and the same columns (``AUDIT_COLUMNS``), so an auditor
gets one record per event with the chain verdict -> rule -> article -> framework.
"""

from __future__ import annotations

import csv
import io
from datetime import UTC, datetime
from typing import Any

from governance_api.schemas import AUDIT_COLUMNS, AuditEventOut
from src.models import PUBLIC_LABELS

# A spreadsheet runs a cell that starts with one of these as a formula.
_FORMULA_START = ("=", "+", "-", "@", "\t", "\r")


def export_stamp(moment: datetime | None = None) -> str:
    """A UTC stamp safe in a file name, e.g. 20261030T151955Z."""
    return (moment or datetime.now(UTC)).strftime("%Y%m%dT%H%M%SZ")


def _cell(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    text = "; ".join(str(v) for v in value) if isinstance(value, list) else str(value)
    # Free text (reviewer notes) must reach the auditor as text, never as a formula.
    return f"'{text}" if text.startswith(_FORMULA_START) else text


def to_csv(rows: list[AuditEventOut]) -> str:
    """Header row, then one line per event; LF line ends.

    Starts with a UTF-8 byte-order mark: without it Excel reads the file as
    Windows-1252 and garbles every non-ASCII character in the reviewers' notes.
    """
    out = io.StringIO()
    out.write("\ufeff")
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(AUDIT_COLUMNS)
    for row in rows:
        data = row.model_dump(mode="json")
        writer.writerow([_cell(data[c]) for c in AUDIT_COLUMNS])
    return out.getvalue()


def to_json(rows: list[AuditEventOut], filters: dict[str, Any], exported_at: str) -> dict[str, Any]:
    """The rows with what was exported, when, and under which filters."""
    return {
        "exported_at": exported_at,
        "filters": {k: v for k, v in filters.items() if v is not None},
        "count": len(rows),
        "columns": list(AUDIT_COLUMNS),
        # The export speaks the thesis labels; how the engine's values map to them.
        "labels": {str(status): str(label) for status, label in PUBLIC_LABELS.items()},
        "events": [row.model_dump(mode="json") for row in rows],
    }
