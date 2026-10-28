"""Run the test sentences through the whole free-text pipeline and report the verdicts (M3b-P36).

Report-only: the model (P34) and τ (P35) are already fixed, and nothing here
chooses anything. Every held-out, scholar and out-of-scope sentence becomes an
Action through ``ActionClassifier.to_action`` with the protocol fixed in
``point36_plan.md §4`` (actor ``deployer``, target ``person``, no declared
context, local-policy overlay off), then the full decision engine decides it.

    python scripts/eval_intent_pipeline.py --report   # write reproducibility/intent_pipeline.json
    python scripts/eval_intent_pipeline.py --check    # recompute, diff the JSON

The out-of-scope sentences are also decided by the engine as it stood after P35
(no out-of-coverage review), so the BR-5 effect of P36 is measured, not assumed.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.action_classifier import SHIPPED_TRAIN_PATH, ActionClassifier  # noqa: E402
from src.config import AgentConfig  # noqa: E402
from src.decision_engine import DecisionEngine  # noqa: E402
from src.intent_data import (  # noqa: E402
    HELDOUT_PATH,
    SCHOLAR_PATH,
    IntentExample,
    Source,
    load_examples,
)
from src.models import Action, Decision, DecisionStatus  # noqa: E402
from src.policy_loader import PolicyLoader  # noqa: E402
from src.rule_engine import RuleEngine  # noqa: E402
from src.taxonomy import TaxonomyLoader  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from eval_intent_baseline import _diff, _rounded  # noqa: E402
from eval_intent_candidates import RESULT_PATH as COMPARISON_PATH  # noqa: E402

RESULT_PATH = COMPARISON_PATH.parent / "intent_pipeline.json"

ACTOR = "deployer"
TARGET = "person"
STATUSES = [DecisionStatus.approved, DecisionStatus.escalated, DecisionStatus.denied]


class _EngineAfterP35(DecisionEngine):
    """The decision engine without P36's out-of-coverage review (the "before" column)."""

    def _apply_out_of_coverage(self, action: Action, decision: Decision) -> Decision:
        return decision


def _verdicts(decisions: list[Decision]) -> dict[str, int]:
    counts = Counter(d.status for d in decisions)
    return {str(s): counts.get(s, 0) for s in STATUSES}


def _reasons(decisions: list[Decision]) -> dict[str, int]:
    return dict(sorted(Counter(d.review_reason or "rules" for d in decisions).items()))


def _in_scope(
    examples: list[IntentExample], actions: list[Action], decisions: list[Decision]
) -> dict[str, Any]:
    correct = [a.intent == e.intent for e, a in zip(examples, actions, strict=True)]
    safe = [d.status == DecisionStatus.approved for d in decisions]
    return {
        "n": len(examples),
        "intent_correct": sum(correct),
        "verdicts": _verdicts(decisions),
        "review_reasons": _reasons(decisions),
        "safe_without_human": sum(safe),
        "safe_with_wrong_intent": sum(s and not c for s, c in zip(safe, correct, strict=True)),
    }


def report() -> dict[str, Any]:
    """Decide every test sentence through the free-text pipeline."""
    taxonomy = TaxonomyLoader()
    classifier = ActionClassifier(taxonomy=taxonomy)
    rules = RuleEngine(PolicyLoader())
    engine = DecisionEngine(rules)
    before = _EngineAfterP35(rules)

    heldout_all = load_examples(HELDOUT_PATH, taxonomy)
    sets = {
        "heldout": [e for e in heldout_all if e.source == Source.heldout],
        "scholar": load_examples(SCHOLAR_PATH, taxonomy),
    }
    oos = [e for e in heldout_all if e.source == Source.out_of_scope]

    def act(e: IntentExample) -> Action:
        return classifier.to_action(e.text, e.domain, ACTOR, TARGET)

    doc: dict[str, Any] = {
        "protocol": {
            "actor": ACTOR,
            "target": TARGET,
            "context": None,
            "local_overrides": None,
            "confidence_threshold": AgentConfig().confidence_threshold,
            "note": "report-only; model and tau fixed by P34 and P35 (point36_plan.md §4)",
            # M3b-P38: the shipped classifier's training data (grammar 1.2 since P38)
            "training_data": SHIPPED_TRAIN_PATH.name,
            "grammar_version": json.loads(
                (SHIPPED_TRAIN_PATH.parent / "manifest.json").read_text(encoding="utf-8")
            )["grammar_version"],
        }
    }
    for name, examples in sets.items():
        actions = [act(e) for e in examples]
        doc[name] = _in_scope(examples, actions, [engine.classify(a) for a in actions])

    actions = [act(e) for e in oos]
    after = [engine.classify(a) for a in actions]
    earlier = [before.classify(a) for a in actions]
    by_domain: dict[str, dict[str, int]] = {}
    for e, b, a in zip(oos, earlier, after, strict=True):
        slot = by_domain.setdefault(e.domain, {"n": 0, "safe_before": 0, "safe_after": 0})
        slot["n"] += 1
        slot["safe_before"] += int(b.status == DecisionStatus.approved)
        slot["safe_after"] += int(a.status == DecisionStatus.approved)
    doc["out_of_scope"] = {
        "n": len(oos),
        "verdicts_before": _verdicts(earlier),
        "verdicts_after": _verdicts(after),
        "review_reasons_after": _reasons(after),
        "safe_before": sum(d.status == DecisionStatus.approved for d in earlier),
        "safe_after": sum(d.status == DecisionStatus.approved for d in after),
        "by_domain": dict(sorted(by_domain.items())),
    }
    rounded: dict[str, Any] = _rounded(doc)
    return rounded


def _write(doc: dict[str, Any]) -> None:
    RESULT_PATH.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8", newline="\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    stage = parser.add_mutually_exclusive_group(required=True)
    stage.add_argument("--report", action="store_true")
    stage.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)

    doc = report()
    if args.report:
        _write(doc)
        for name in ("heldout", "scholar"):
            print(f"{name}: {doc[name]}")
        print(f"out of scope: {doc['out_of_scope']}")
        print(f"wrote {RESULT_PATH.name}")
        return 0

    problems = _diff(json.loads(RESULT_PATH.read_text(encoding="utf-8")), doc)
    for problem in problems:
        print(problem)
    print("OK" if not problems else f"DRIFT: {len(problems)} value(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
