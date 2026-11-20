"""Re-run the whole M5 agent run in one line (M5 steps 49A, 50, 50A, 51, 52, 52A).

    python -m governance_eval all [--check] [--database PATH]
    python -m governance_eval labels [--check]
    python -m governance_eval freetext [--check] [--database PATH]

Run from agent/. ``all`` checks that the case set is the committed one, runs every
structured case through the case store's service into a fresh scratch store, measures
latency, writes the baseline, Oversight Frequency and the precedence sensitivity to
reproducibility/simulation/run/, then does what ``freetext`` and ``labels`` do.
``freetext`` sends the outside authors' sentences through the service with the
classifier on, into its own scratch store (M5-P50), and writes run/freetext_*.
``labels`` alone reads the committed decisions and the labellers' returns and writes the
agreement report (reproducibility/simulation/gold/) and the adjudication sheets
(docs/Supervisor Checks/). With --check nothing is written: the deterministic files are
rebuilt and compared byte for byte, and for ``all`` the latency verdict is checked (exit 1
on any difference, or if the agent path misses the p95 target; the end-to-end figure with
the store write is reported beside it).
"""

from __future__ import annotations

import argparse
import json
import tempfile
from pathlib import Path
from typing import Any

from governance_eval import final, freetext, gold, latency, oversight, run, sensitivity
from governance_sim import generate

DETERMINISTIC = (
    "run_info.json",
    "decisions.jsonl",
    "baseline.jsonl",
    "oversight.json",
    "oversight.md",
    "sensitivity.json",
)


FREEZE_1_2_RECORD = "freeze_1_2_content_recommendation.jsonl"


class StaleCaseSetError(RuntimeError):
    """The case files differ from what the generator produces: regenerate first."""


def _consistent(records: list[dict[str, Any]], sens: dict[str, Any]) -> None:
    default = sens["per_case"]["most_restrictive_wins"]
    for r, s in zip(records, default, strict=True):
        for k in ("status_label", "review_reason", "hold_reason", "leading_rule_id"):
            if r[k] != s[k]:
                raise RuntimeError(f"{r['case_id']}: in-process {k} differs from the service run")


def produce(database_path: Path) -> tuple[dict[str, bytes], dict[str, Any]]:
    """(the deterministic files by name, the latency report)."""
    stale = [n for n, d in generate.render().items() if (run.SIM_DIR / n).read_bytes() != d]
    if stale:
        raise StaleCaseSetError(f"case files differ from the generator: {', '.join(stale)}")
    cases = run.load_cases()
    records, end_to_end = run.run(cases, run.make_service(run.fresh_store(database_path)))
    sens = sensitivity.report(cases)
    _consistent(records, sens)
    failures = {c.case_id: str(c.targeted_failure) for c in cases if c.case_set == "adversarial"}
    # The content-recommendation cases as freeze 1.2 decided them (a fixed record, P30AH).
    before = run.OUT_DIR / FREEZE_1_2_RECORD
    freeze_1_2 = (
        [json.loads(line) for line in before.read_text(encoding="utf-8").splitlines() if line]
        if before.exists()
        else None
    )
    over = oversight.report(records, failures, freeze_1_2)
    files = {
        "run_info.json": run.json_bytes(run.run_info()),
        "decisions.jsonl": run.jsonl(records),
        "baseline.jsonl": run.jsonl(run.baseline(cases)),
        "oversight.json": run.json_bytes(over),
        "oversight.md": oversight.markdown(over).encode("utf-8"),
        "sensitivity.json": run.json_bytes(sens),
    }
    return files, latency.report(latency.agent_path(cases), end_to_end)


FREETEXT_FILES = ("freetext_decisions.jsonl", "freetext.json", "freetext.md")


def produce_freetext(database_path: Path) -> dict[str, bytes]:
    """The free-text set through the service with the classifier (M5-P50), by file name."""
    from governance_sim import worksheets

    issued, key = worksheets.render()
    items = freetext.sentences(issued, json.loads(key))
    records = freetext.run(items, freetext.make_service(run.fresh_store(database_path)))
    doc = freetext.report(items, records)
    return {
        "freetext_decisions.jsonl": run.jsonl(records),
        "freetext.json": run.json_bytes(doc),
        "freetext.md": freetext.markdown(doc).encode("utf-8"),
    }


def _records(decisions: bytes) -> list[dict[str, Any]]:
    return [json.loads(line) for line in decisions.decode("utf-8").splitlines() if line]


def _stale_labels(records: list[dict[str, Any]]) -> list[str]:
    files = gold.produce(records)
    return [p.name for p, d in files.items() if not p.exists() or p.read_bytes() != d]


def _write_labels(records: list[dict[str, Any]]) -> None:
    for path, data in gold.produce(records).items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        print(f"written: {path.name}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="governance_eval", description=__doc__)
    parser.add_argument("command", choices=("all", "labels", "freetext", "final"))
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--database", default=None, help="scratch SQLite file for the run")
    args = parser.parse_args(argv)
    if args.command == "freetext":
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            ft = produce_freetext(Path(args.database or Path(tmp) / "m5_freetext.db"))
        if not args.check:
            for name, data in ft.items():
                (run.OUT_DIR / name).write_bytes(data)
                print(f"written: {name}")
            return 0
        stale = [n for n, d in ft.items() if (run.OUT_DIR / n).read_bytes() != d]
        for n in stale:
            print(f"differs: {n}")
        print("OK" if not stale else "FAILED")
        return 0 if not stale else 1
    if args.command == "final":
        # M6-P52: reads committed files only; writes only under reproducibility/evaluation/.
        produced = final.produce()
        if not args.check:
            for path, data in produced.items():
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
                print(f"written: {path.name}")
            return 0
        stale = [p.name for p, d in produced.items() if not p.exists() or p.read_bytes() != d]
        for n in stale:
            print(f"differs: {n}")
        print("OK" if not stale else "FAILED")
        return 0 if not stale else 1
    if args.command == "labels":
        records = gold.committed_records()
        if not args.check:
            _write_labels(records)
            return 0
        stale = _stale_labels(records)
        for n in stale:
            print(f"differs: {n}")
        print("OK" if not stale else "FAILED")
        return 0 if not stale else 1
    if args.check:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            files, lat = produce(Path(args.database or Path(tmp) / "m5_check.db"))
            ft = produce_freetext(Path(tmp) / "m5_freetext_check.db")
        stale = [n for n, d in {**files, **ft}.items() if (run.OUT_DIR / n).read_bytes() != d]
        stale += _stale_labels(_records(files["decisions.jsonl"]))
        for n in stale:
            print(f"differs: {n}")
        # The requirement is on rule evaluation (the agent path); the store write is
        # disk-bound and reported beside it (point48_plan.md addendum A).
        ok = lat["agent_path"]["pass"]
        print(
            f"latency p95 agent {lat['agent_path']['p95_ms']} ms, end to end {lat['end_to_end_with_store']['p95_ms']} ms: {'PASS' if ok else 'FAIL'}"
        )
        print("OK" if not stale and ok else "FAILED")
        return 0 if not stale and ok else 1
    files, lat = produce(Path(args.database) if args.database else run.DEFAULT_DB)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        ft = produce_freetext(Path(tmp) / "m5_freetext.db")
    run.OUT_DIR.mkdir(parents=True, exist_ok=True)
    for name, data in {**files, **ft, "latency.json": run.json_bytes(lat)}.items():
        (run.OUT_DIR / name).write_bytes(data)
        print(f"written: {name}")
    _write_labels(_records(files["decisions.jsonl"]))
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
