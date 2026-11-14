"""Step 50: every structured M5 case through the case store's service (classifier off).

The per-case record keeps what M6 needs and nothing that varies between runs (no
timestamps, no store ids), so ``decisions.jsonl`` is byte-reproducible. The database
file is a scratch store for browsing the run in the dashboard; it is not committed.
"""

from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path
from typing import Any

from governance_api.schemas import CaseOut
from governance_api.service import GovernanceService
from governance_api.settings import ApiSettings
from governance_api.store import CaseStore
from governance_sim.cases import AGENT_ROOT, Case

SIM_DIR = AGENT_ROOT / "reproducibility" / "simulation"
OUT_DIR = SIM_DIR / "run"
CASE_FILES = (
    "cases_education.jsonl",
    "cases_healthcare.jsonl",
    "cases_subcase.jsonl",
    "cases_adversarial.jsonl",
    "cases_oversight.jsonl",
)
DEFAULT_DB = AGENT_ROOT / "var" / "m5_run.db"

# What a record repeats from the case, beside the agent's answer.
_CASE_FIELDS = (
    "case_id",
    "case_set",
    "report_domain",
    "domain",
    "intent",
    "actor",
    "deployer_kind",
    "context_id",
    "fact_slot",
    "condition_side",
    "adversarial_kind",
    # P47 addendum C: the intended label from the signed criteria (not gold) and its stratum.
    "intended_label",
    "stratum",
)


def load_cases(sim_dir: Path = SIM_DIR) -> list[Case]:
    """The committed structured cases, in file order."""
    cases: list[Case] = []
    for name in CASE_FILES:
        for line in (sim_dir / name).read_text(encoding="utf-8").splitlines():
            if line.strip():
                cases.append(Case.model_validate_json(line))
    return cases


def case_set_hashes(sim_dir: Path = SIM_DIR) -> dict[str, str]:
    return {n: hashlib.sha256((sim_dir / n).read_bytes()).hexdigest() for n in CASE_FILES}


def fresh_store(path: Path) -> str:
    """A new, empty SQLite store at *path* (any earlier run file there is replaced)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.unlink(missing_ok=True)
    return f"sqlite:///{path.as_posix()}"


def make_service(database_url: str) -> GovernanceService:
    settings = ApiSettings(database_url=database_url, enable_classifier=False)
    return GovernanceService(settings, CaseStore(database_url), None)


def record(case: Case, out: CaseOut) -> dict[str, Any]:
    d = out.decision
    lead = out.leading_citation
    return {
        **{k: getattr(case, k) for k in _CASE_FIELDS},
        "status_label": str(d.status_label),
        "state": str(out.state),
        "sent_to_human": str(out.state) == "pending",
        "review_reason": d.review_reason,
        "hold_reason": d.hold_reason,
        "case_review_reason": out.case_review_reason,
        "declared_control": d.declared_control,
        "exception": d.exception,
        "coverage": d.coverage,
        "leading_rule_id": lead.rule_id if lead else None,
        "leading_framework": lead.framework if lead else None,
        "leading_anchor": lead.source_anchor if lead else None,
        "cited_rules": list(d.cited_rules),
        "rationale": d.rationale,
        "recommended_human_action": d.recommended_human_action,
        "agent_versions": out.agent_versions,
    }


def run(cases: list[Case], service: GovernanceService) -> tuple[list[dict[str, Any]], list[float]]:
    """(one record per case, the end-to-end milliseconds per case incl. the store write)."""
    records: list[dict[str, Any]] = []
    elapsed: list[float] = []
    for case in cases:
        request = case.to_request()
        t0 = time.perf_counter()
        out = service.create_case(request)
        elapsed.append((time.perf_counter() - t0) * 1000)
        records.append(record(case, out))
    return records, elapsed


def baseline(cases: list[Case]) -> list[dict[str, Any]]:
    """Step 51: no governance, so every action executes without a human."""
    return [
        {"case_id": c.case_id, "status_label": "Safe", "sent_to_human": False, "executes": True}
        for c in cases
    ]


def run_info(sim_dir: Path = SIM_DIR) -> dict[str, Any]:
    """The case set the run used, by hash: a changed case file means the run is stale."""
    return {
        "description": "M5 run of the agent on the committed case set (M5-P48). Re-run with `python -m governance_eval all`.",
        "case_set_sha256": case_set_hashes(sim_dir),
        "classifier": False,
        "store": "a scratch SQLite file (default agent/var/m5_run.db), not committed",
    }


def jsonl(records: list[dict[str, Any]]) -> bytes:
    return "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records).encode("utf-8")


def json_bytes(doc: Any) -> bytes:
    return (json.dumps(doc, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
