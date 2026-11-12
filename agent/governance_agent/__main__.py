from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from src.config import LEGAL_BASIS, AgentConfig
from src.decision_engine import DecisionEngine
from src.explainer import ExplainerModule
from src.models import (
    PUBLIC_LABELS,
    Action,
    ActionContext,
    AutonomyLevel,
    DecisionStatus,
    Explanation,
)
from src.policy_loader import LoadStats, PolicyLoader
from src.rule_engine import RuleEngine

_BORDER = "=" * 64


def _build_pipeline(
    rules_path: Path | None,
    local_overrides: Path | None = None,
) -> tuple[DecisionEngine, ExplainerModule, PolicyLoader]:
    loader = PolicyLoader(rules_path=rules_path) if rules_path else PolicyLoader()
    # P30Z (G-17) — one config for both consumers: an explainer without the overlay
    # would cite LOCAL-POLICY but lose the policy's own reason text.
    config = AgentConfig(local_overrides_path=str(local_overrides) if local_overrides else None)
    engine = RuleEngine(loader, config)
    return DecisionEngine(engine, config), ExplainerModule(loader, config), loader


def _print_text(
    action: Action,
    explanation: Explanation,
    stats: LoadStats,
) -> None:
    label = PUBLIC_LABELS[explanation.decision_status].upper()
    print(_BORDER)
    print(f"  GOVERNANCE VERDICT: {label}")
    print(_BORDER)
    print(f"Intent  : {action.intent}")
    print(f"Actor   : {action.actor}")
    print(f"Target  : {action.target}")
    print(f"Domain  : {action.domain}")
    ctx = ActionContext.from_payload(action.payload)
    if ctx.autonomy_level != AutonomyLevel.unspecified:
        print(f"Autonomy: {ctx.autonomy_level} (declared context)")
    print()
    print("RATIONALE")
    for line in explanation.summary.split(". "):
        if line:
            print(f"  {line.rstrip('.')}.")
    print()
    if explanation.citations:
        shown = len(explanation.citations)
        total = explanation.total_cited
        header = f"CITED RULES ({shown} of {total})" if total > shown else f"CITED RULES ({shown})"
        print(header)
        for i, c in enumerate(explanation.citations, 1):
            cat = c.category or "—"
            text = c.raw_sentence[:120] + "..." if len(c.raw_sentence) > 120 else c.raw_sentence
            print(f"  {i}. {c.rule_id}")
            print(f"     Framework : {c.framework:<14} Anchor    : {c.source_anchor}")
            print(f"     Severity  : {c.severity:<14} Category  : {cat}")
            print(f"     Obligation: {c.obligation}")
            print(f'     Text      : "{text}"')
            print()
        if total > shown:
            print(f"  ... and {total - shown} more rule(s) — full list in JSON output / audit log.")
            print()
    else:
        print("CITED RULES")
        print("  None — no matching rules found for this domain/actor combination.")
        print()
    print("RECOMMENDED ACTION")
    print(f"  {explanation.recommended_human_action or 'None'}")
    print()
    loaded = stats.get("loaded", 0)
    skipped = stats.get("skipped_schema", 0) + stats.get("skipped_pydantic", 0)
    print(f"Corpus: {loaded} rules loaded, {skipped} skipped")
    print(f"Legal basis: {LEGAL_BASIS}")
    print(_BORDER)


def _run_classify(args: argparse.Namespace) -> int:
    """Execute the classify subcommand and return an exit code."""
    rules_path = Path(args.rules_path) if args.rules_path else None
    overrides = Path(args.local_overrides) if args.local_overrides else None
    clf, exp, loader = _build_pipeline(rules_path, overrides)
    # P30G — carry declared human-control context into the action's payload.
    context_payload: dict[str, Any] = {}
    if args.autonomy_level:
        context_payload["autonomy_level"] = args.autonomy_level
    if args.human_in_the_loop:
        context_payload["human_in_the_loop"] = True
    action = Action(
        intent=args.intent,
        actor=args.actor,
        target=args.target,
        domain=args.domain,
        payload=context_payload,
    )
    decision = clf.classify(action)
    explanation = exp.explain(decision, action)

    if args.output == "json":
        payload = {
            "action": {
                "intent": action.intent,
                "actor": action.actor,
                "target": action.target,
                "domain": action.domain,
                "payload": action.payload,
                # the validated view the decision engine actually read
                "context": ActionContext.from_payload(action.payload).model_dump(),
            },
            # P30Z (G-05): `status` keeps the internal value; `status_label` is the
            # public one. Additive, so existing consumers read what they always did.
            "decision": {
                **decision.model_dump(),
                "status_label": PUBLIC_LABELS[decision.status],
            },
            "explanation": {
                **explanation.model_dump(exclude={"citations"}),
                "status_label": PUBLIC_LABELS[explanation.decision_status],
                "citations": [c.model_dump() for c in explanation.citations],
            },
            # P30AF (AF-4): what the verdict was checked against
            "legal_basis": LEGAL_BASIS,
        }
        print(json.dumps(payload, indent=2))
    else:
        _print_text(action, explanation, loader.stats())

    return 0 if decision.status == DecisionStatus.approved else 1


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="governance_agent",
        description="Governance Agent — evaluate an AI action against the policy rule corpus.",
    )
    sub = parser.add_subparsers(dest="command")

    p_classify = sub.add_parser(
        "classify",
        help="Classify an action and print a governance verdict.",
    )
    p_classify.add_argument("--intent", required=True, help="Action intent (e.g. grade_override)")
    p_classify.add_argument("--actor", required=True, help="Actor (e.g. provider, operator)")
    p_classify.add_argument("--target", required=True, help="Target (e.g. student, patient)")
    p_classify.add_argument("--domain", required=True, help="Domain (e.g. education, healthcare)")
    p_classify.add_argument(
        "--autonomy-level",
        choices=[lvl.value for lvl in AutonomyLevel],
        default=None,
        dest="autonomy_level",
        help=(
            "Declared human-control level the action carries (recorded, not verified). "
            "At or above what the intent expects, it clears an oversight obligation "
            "only for an advisory intent; an intent that acts on a person stays Needs "
            "Review. It can never clear a block."
        ),
    )
    p_classify.add_argument(
        "--human-in-the-loop",
        action="store_true",
        dest="human_in_the_loop",
        help="Declare a human approves the action before it takes effect.",
    )
    p_classify.add_argument(
        "--output",
        choices=["text", "json"],
        default="text",
        help="Output format (default: text)",
    )
    p_classify.add_argument(
        "--rules-path",
        default=None,
        dest="rules_path",
        help="Override rule corpus path (default: built-in corpus)",
    )
    p_classify.add_argument(
        "--local-overrides",
        default=None,
        dest="local_overrides",
        metavar="PATH",
        help=(
            "Apply an organisation's tighten-only policy overlay. It can only "
            "raise strictness (Safe -> Needs Review -> Blocked), never lower it. "
            "Omitted: the overlay is OFF."
        ),
    )

    args = parser.parse_args()
    if args.command is None:
        parser.print_help()
        sys.exit(1)

    sys.exit(_run_classify(args))


if __name__ == "__main__":
    main()
