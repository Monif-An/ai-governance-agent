"""Latency benchmark for the governance decision path (M5-50A / gap G-14).

Measures per-action wall time for RuleEngine.evaluate, DecisionEngine.classify
and ExplainerModule.explain, separately and end-to-end, over every MVP intent
in both domains. Reports p50/p95/p99 against the 100 ms p95 requirement and
writes the distribution to reproducibility/latency.json.

Deterministic: fixed intent list, fixed actor set, no randomness.
Run from the agent/ directory:  python scripts/bench_latency.py
"""

from __future__ import annotations

import json
import platform
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.decision_engine import DecisionEngine
from src.explainer import ExplainerModule
from src.models import Action
from src.policy_loader import PolicyLoader
from src.rule_engine import RuleEngine
from src.taxonomy import TaxonomyLoader

REPEATS = 20
WARMUP = 3
TARGET_P95_MS = 100.0
ACTORS = ("provider", "deployer", "operator")
OUT = Path("reproducibility/latency.json")


def pct(xs: list[float], q: float) -> float:
    """Nearest-rank percentile on a sorted copy."""
    s = sorted(xs)
    if not s:
        return 0.0
    k = max(0, min(len(s) - 1, int(round(q / 100 * (len(s) - 1)))))
    return s[k]


def main() -> int:
    loader = PolicyLoader()
    stats = loader.stats()
    engine = RuleEngine(loader)
    decider = DecisionEngine(engine)
    explainer = ExplainerModule(loader)

    tax = TaxonomyLoader()
    intents = sorted(tax.labels())
    domains = ("education", "healthcare")

    cases = [
        Action(intent=i, actor=a, target="subject", domain=d)
        for i in intents
        for d in domains
        for a in ACTORS
    ]

    # Warm up caches (glossary, practices, taxonomy) so the first call is not an outlier.
    for _ in range(WARMUP):
        for act in cases[:6]:
            explainer.explain(decider.classify(act))

    match_ms: list[float] = []
    decide_ms: list[float] = []
    explain_ms: list[float] = []
    total_ms: list[float] = []

    for _ in range(REPEATS):
        for act in cases:
            t0 = time.perf_counter()
            engine.evaluate(act)
            t1 = time.perf_counter()
            decision = decider.classify(act)
            t2 = time.perf_counter()
            explainer.explain(decision)
            t3 = time.perf_counter()
            match_ms.append((t1 - t0) * 1000)
            decide_ms.append((t2 - t1) * 1000)
            explain_ms.append((t3 - t2) * 1000)
            total_ms.append((t3 - t0) * 1000)

    stages = {
        "rule_engine_match": match_ms,
        "decision_engine_classify": decide_ms,
        "explainer_explain": explain_ms,
        "end_to_end": total_ms,
    }

    print(
        f"corpus: {stats.get('loaded')} rules loaded, "
        f"{stats.get('skipped_schema', 0) + stats.get('skipped_pydantic', 0)} skipped"
    )
    print(
        f"cases : {len(intents)} intents x {len(domains)} domains x {len(ACTORS)} actors "
        f"= {len(cases)}; {REPEATS} repeats = {len(total_ms)} samples per stage"
    )
    print(
        f"host  : Python {platform.python_version()} on {platform.system()} "
        f"{platform.release()} / {platform.machine()}"
    )
    print()
    print(f"{'stage':28} {'p50':>9} {'p95':>9} {'p99':>9} {'max':>9}   (ms)")
    print("-" * 78)
    report: dict[str, dict[str, float]] = {}
    for name, xs in stages.items():
        row = {
            "p50_ms": round(pct(xs, 50), 4),
            "p95_ms": round(pct(xs, 95), 4),
            "p99_ms": round(pct(xs, 99), 4),
            "max_ms": round(max(xs), 4),
            "mean_ms": round(statistics.mean(xs), 4),
            "n": len(xs),
        }
        report[name] = row
        print(
            f"{name:28} {row['p50_ms']:9.3f} {row['p95_ms']:9.3f} "
            f"{row['p99_ms']:9.3f} {row['max_ms']:9.3f}"
        )

    e2e_p95 = report["end_to_end"]["p95_ms"]
    verdict = "PASS" if e2e_p95 < TARGET_P95_MS else "FAIL"
    print()
    print(
        f"Requirement: end-to-end p95 < {TARGET_P95_MS:.0f} ms  ->  " f"{e2e_p95:.3f} ms  {verdict}"
    )

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(
        json.dumps(
            {
                "target_p95_ms": TARGET_P95_MS,
                "verdict": verdict,
                "corpus_rules": stats.get("loaded"),
                "cases": len(cases),
                "repeats": REPEATS,
                "host": {
                    "python": platform.python_version(),
                    "system": f"{platform.system()} {platform.release()}",
                    "machine": platform.machine(),
                },
                "stages": report,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    print(f"written: {OUT}")
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
