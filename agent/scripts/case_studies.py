"""Worked case studies, generated and pinned (M3a-P30N).

    python scripts/case_studies.py           # write reproducibility/case_studies.json + print the table
    python scripts/case_studies.py --check   # recompute, exit 1 if the committed artefact differs

The thesis case-study table is produced here rather than typed by hand: a hand-typed
table went stale three rows out of six when P30J/P30K/P30H moved under it. ``CASES``
is the single source of truth; ``tests/test_case_studies.py`` imports it and pins each
case's verdict, dominant citation and hold, so a corpus, matrix or engine change fails
the suite instead of silently invalidating a published table.

The pipeline is the CLI's, with the shipped configuration (local-policy overlay OFF).
Deterministic: fixed cases, no randomness, no clock. Run from agent/.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.config import LEGAL_BASIS, AgentConfig  # noqa: E402
from src.decision_engine import DecisionEngine  # noqa: E402
from src.explainer import ExplainerModule  # noqa: E402
from src.models import PUBLIC_LABELS, Action  # noqa: E402
from src.policy_loader import PolicyLoader  # noqa: E402
from src.rule_engine import RuleEngine  # noqa: E402

OUT = Path("reproducibility/case_studies.json")
ACTOR = "provider"  # as verdict_spread.py and the gold set


class Case(NamedTuple):
    domain: str
    intent: str
    context: str | None  # declared autonomy level; None = nothing declared
    demonstrates: str
    # M3a-P30AD: the acting party; a deployer's own duty is shown on a deployer's case.
    actor: str = ACTOR


CASES: tuple[Case, ...] = (
    Case("education", "grade_override", None, "an oversight duty fires"),
    Case("education", "grade_override", "human_in_the_loop", "a declaration does not clear it"),
    Case("education", "proctoring_flag", None, "a prohibited practice blocks"),
    Case("education", "proctoring_flag", "human_in_the_loop", "anti-loophole: still blocked"),
    Case("education", "proctoring_flag", "advisory", "anti-loophole, second safeguard"),
    Case("education", "automated_expulsion", "human_in_the_loop", "held: practice arguable"),
    Case(
        "healthcare",
        "diagnostic_suggestion",
        "advisory",
        "held: condition unestablished",
        "deployer",
    ),
    Case("education", "feedback_generation", "advisory", "high-risk: declaration not accepted"),
    Case("healthcare", "clinical_documentation", "advisory", "not high-risk: no oversight duty"),
)


def _versions() -> dict[str, Any]:
    root = Path("corpus")

    def field(rel: str, key: str) -> Any:
        return json.loads((root / rel).read_text(encoding="utf-8"))[key]

    return {
        "corpus_freeze": field("corpus_freeze.json", "version"),
        "taxonomy_version": field("taxonomy/action_intents.json", "taxonomy_version"),
        "matrix_version": field("taxonomy/intent_practices.json", "matrix_version"),
        "practices_version": field("taxonomy/art5_practices.json", "practices_version"),
        "system_kinds_version": field("taxonomy/system_kinds.json", "version"),
        "act_scope_version": field("taxonomy/act_scope.json", "version"),
        "legal_basis": LEGAL_BASIS,
    }


def run() -> dict[str, Any]:
    """Execute every case end to end and return the artefact."""
    config = AgentConfig()
    loader = PolicyLoader()
    decider = DecisionEngine(RuleEngine(loader, config), config)
    explainer = ExplainerModule(loader, config)
    anchors = {r.rule_id: r.source_anchor for r in loader.all_rules()}

    rows = []
    for case in CASES:
        payload = {"autonomy_level": case.context} if case.context else {}
        action = Action(
            intent=case.intent, actor=case.actor, target="x", domain=case.domain, payload=payload
        )
        decision = decider.classify(action)
        explanation = explainer.explain(decision, action)
        lead = explanation.citations[0] if explanation.citations else None
        held = decision.cited_rules[0] if decision.hold_reason else None
        rows.append(
            {
                "domain": case.domain,
                "intent": case.intent,
                "actor": case.actor,
                "context": case.context,
                "demonstrates": case.demonstrates,
                "verdict": PUBLIC_LABELS[decision.status],
                "dominant_rule": lead.rule_id if lead else None,
                "dominant_anchor": lead.source_anchor if lead else None,
                "total_cited": explanation.total_cited,
                "hold_reason": decision.hold_reason,
                "hold_rule": held,
                "hold_anchor": anchors.get(held) if held else None,
                "rationale": decision.rationale,
                "recommended_human_action": explanation.recommended_human_action,
            }
        )
    stats = loader.stats()
    return {
        "actor": ACTOR,
        "local_overrides": config.local_overrides_path,
        "corpus_rules": stats.get("loaded", 0),
        "corpus_skipped": stats.get("skipped_schema", 0) + stats.get("skipped_pydantic", 0),
        **_versions(),
        "cases": rows,
    }


def render(artefact: dict[str, Any]) -> str:
    """The paste-ready Markdown table."""
    lines = [
        "| # | Domain | Intent | Declared context | Verdict | Dominant citation | Hold | Demonstrates |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for i, c in enumerate(artefact["cases"], 1):
        hold = f"{c['hold_reason']} ({c['hold_anchor']})" if c["hold_reason"] else "-"
        lines.append(
            f"| {i} | {c['domain']} | `{c['intent']}` | {c['context'] or 'none'} | "
            f"{c['verdict']} | `{c['dominant_anchor']}` | {hold} | {c['demonstrates']} |"
        )
    return "\n".join(lines)


def _dump(artefact: dict[str, Any]) -> str:
    return json.dumps(artefact, indent=2, ensure_ascii=False) + "\n"


def main() -> int:
    artefact = run()
    if "--check" in sys.argv[1:]:
        committed = OUT.read_text(encoding="utf-8") if OUT.exists() else ""
        if committed != _dump(artefact):
            print(f"{OUT} differs from a fresh run; regenerate it and review the change.")
            return 1
        print("OK")
        return 0
    OUT.write_text(_dump(artefact), encoding="utf-8", newline="\n")
    print(render(artefact))
    print(f"\n{len(artefact['cases'])} cases -> {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
