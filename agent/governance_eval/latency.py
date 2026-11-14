"""Step 50A: latency on M5's own cases against the < 100 ms p95 requirement.

Two figures, reported apart: the agent path (decision + explanation, in-process, as
scripts/bench_latency.py measures it) and end to end through the service including the
store write. Timings vary between runs, so this file is checked for its verdict, not
byte for byte.
"""

from __future__ import annotations

import statistics
import time
from typing import Any

from governance_eval.engine import Engine, quiet_audit, to_action
from governance_sim.cases import Case

TARGET_P95_MS = 100.0


def percentile(xs: list[float], q: float) -> float:
    """The same percentile as scripts/bench_latency.py (rounded rank on a sorted copy)."""
    s = sorted(xs)
    return s[max(0, min(len(s) - 1, int(round(q / 100 * (len(s) - 1)))))]


def summary(ms: list[float]) -> dict[str, Any]:
    return {
        "n": len(ms),
        "mean_ms": round(statistics.fmean(ms), 3),
        "p50_ms": round(percentile(ms, 50), 3),
        "p95_ms": round(percentile(ms, 95), 3),
        "p99_ms": round(percentile(ms, 99), 3),
        "max_ms": round(max(ms), 3),
        "pass": percentile(ms, 95) < TARGET_P95_MS,
    }


def agent_path(cases: list[Case], engine: Engine | None = None) -> list[float]:
    """Milliseconds per case for decision + explanation, after one warm-up pass."""
    engine = engine or Engine()
    actions = [to_action(c.to_request()) for c in cases]
    out: list[float] = []
    with quiet_audit():
        for a in actions[:20]:
            engine.explainer.explain(engine.decider.classify(a), a)
        for a in actions:
            t0 = time.perf_counter()
            engine.explainer.explain(engine.decider.classify(a), a)
            out.append((time.perf_counter() - t0) * 1000)
    return out


def report(agent_ms: list[float], end_to_end_ms: list[float]) -> dict[str, Any]:
    return {
        "description": "Latency on the M5 case set (M5-P48, step 50A). Not byte-reproducible: timings vary between runs; the verdict against the target is what is checked.",
        "requirement": f"rule evaluation (the agent path) p95 < {TARGET_P95_MS:g} ms; the end-to-end figure with the SQLite store write is reported beside it and is disk-bound",
        "agent_path": summary(agent_ms),
        "end_to_end_with_store": summary(end_to_end_ms),
    }
