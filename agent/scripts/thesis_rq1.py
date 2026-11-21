"""RQ1's annotation rounds, for the thesis (M6-P56).

    python scripts/thesis_rq1.py --write   # agent/reproducibility/thesis/rq1_rounds.json
    python scripts/thesis_rq1.py --check   # rebuild and compare byte for byte

Every round is reported, not only the best (M6Next §5 rule 2). Rounds 1-3 are the frozen
files ``corpus/gold/gold_standard_round{n}.jsonl``; the current gold file is the last round.
A clause passes by ``scripts/eval_gold.py``'s own rule (text, anchor and segmentation all
correct), imported from that script so the two cannot disagree.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

AGENT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AGENT))

from governance_eval.bootstrap import wilson  # noqa: E402

GOLD_DIR = AGENT / "corpus" / "gold"
OUT = AGENT / "reproducibility" / "thesis" / "rq1_rounds.json"


def _eval_gold() -> Any:
    spec = importlib.util.spec_from_file_location(
        "eval_gold_for_rq1", AGENT / "scripts" / "eval_gold.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def rounds() -> list[tuple[int, list[dict[str, Any]]]]:
    eg = _eval_gold()
    current = eg.load_jsonl(GOLD_DIR / "gold_standard.jsonl")
    last = max(r.get("annotation_round", 1) for r in current)
    out = []
    for n in range(1, last):
        path = GOLD_DIR / f"gold_standard_round{n}.jsonl"
        if path.exists():
            out.append((n, eg.load_jsonl(path)))
    out.append((last, current))
    return out


def numbers() -> dict[str, Any]:
    eg = _eval_gold()
    result = []
    previous: dict[str, bool] | None = None
    for n, records in rounds():
        judged = [r for r in records if r["gold"]["text_correct"] is not None]
        ok = {r["clause_id"]: bool(eg.passed(r)) for r in judged}
        correct = sum(ok.values())
        by_fw = {}
        for fw in eg.FRAMEWORKS:
            rs = [r for r in judged if r["framework"] == fw]
            if rs:
                by_fw[fw] = f"{sum(eg.passed(r) for r in rs)}/{len(rs)}"
        result.append(
            {
                "round": n,
                "count": f"{correct}/{len(judged)}",
                "percent": round(100 * correct / len(judged), 1),
                "wilson_95": wilson(correct, len(judged)),
                "by_framework": by_fw,
                "verdicts_changed_from_previous": (
                    None
                    if previous is None
                    else sum(1 for c, v in ok.items() if c in previous and previous[c] != v)
                ),
                "clauses_new_since_previous": (
                    None if previous is None else sum(1 for c in ok if c not in previous)
                ),
            }
        )
        previous = ok
    return {
        "description": "RQ1, policy parsing accuracy, in every annotation round (scripts/thesis_rq1.py). A clause passes when its text, anchor and segmentation are all judged correct (scripts/eval_gold.py). Rounds annotated the corpus as it then was; the corpus was repaired between rounds, never the annotations to raise the score.",
        "target_percent": eg.TARGET_ACCURACY,
        "rounds": result,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true")
    mode.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    data = (json.dumps(numbers(), indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    if args.write:
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_bytes(data)
        print(f"wrote {OUT.relative_to(AGENT)}")
        return 0
    ok = OUT.exists() and OUT.read_bytes() == data
    print("OK" if ok else "DRIFT: rq1_rounds.json differs")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
