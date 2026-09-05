"""Measure the verdict spread across every action-intent in the taxonomy.

M3a-P30E deliverable (plan §4.5.6): after the Part B obligation fix and the
Part C intent-relevant blocking, re-run all taxonomy intents against the live
corpus and report how many resolve to Safe / Needs Review / Blocked, plus the
blocking surface (critical|prohibited rules) in each MVP domain pool.

    python scripts/verdict_spread.py

The number this prints is what decides whether M5-P48's target verdict mix is
reachable: the agent must be *capable* of all three verdicts before the M5 case
generator can stratify cases to any target distribution.
"""

from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config import AgentConfig  # noqa: E402
from src.decision_engine import DecisionEngine  # noqa: E402
from src.models import Action, Obligation, Severity  # noqa: E402
from src.policy_loader import PolicyLoader  # noqa: E402
from src.rule_engine import RuleEngine  # noqa: E402
from src.taxonomy import TaxonomyLoader  # noqa: E402

_STATUS_LABEL = {"approved": "Safe", "escalated": "Needs Review", "denied": "Blocked"}


def _domain_of(intent: str, tax: TaxonomyLoader) -> str:
    spec = tax.get(intent)
    return spec.domain if spec is not None else "education"


def main() -> None:
    loader = PolicyLoader()
    config = AgentConfig()
    engine = RuleEngine(loader, config)
    decider = DecisionEngine(engine)
    tax = TaxonomyLoader()

    print("Blocking surface (critical | prohibited rules per MVP domain pool):")
    for domain in ("education", "healthcare"):
        pool = loader.query_for_domains(config.domains_for(domain))
        blocking = [
            r
            for r in pool
            if r.severity == Severity.critical or r.obligation == Obligation.prohibited
        ]
        print(f"  {domain:11s} pool {len(pool):4d}  blocking: {len(blocking)}")

    # M3a-P30G — measure the spread under three context regimes:
    #   none   : no declared context (rule-derived verdict; the P30E/P30F baseline)
    #   benign : each intent declares exactly the human control it expects
    #            (autonomy_level = IntentSpec.expected_autonomy) -> oversight satisfied
    #   risky  : each intent declares fully_autonomous -> oversight never satisfied
    # Only the oversight path can move; blocks are unaffected by context (§4).
    context = "none"
    for arg in sys.argv[1:]:
        if arg.startswith("--context="):
            context = arg.split("=", 1)[1]

    def _payload_for(intent: str) -> dict:
        if context == "benign":
            exp = tax.expected_autonomy(intent)
            return {"autonomy_level": exp.value} if exp is not None else {}
        if context == "risky":
            return {"autonomy_level": "fully_autonomous"}
        return {}

    print(f"\nVerdict per intent (context={context}):")
    spread: Counter[str] = Counter()
    for intent in tax.labels():
        domain = _domain_of(intent, tax)
        action = Action(
            intent=intent,
            actor="provider",
            target="x",
            domain=domain,
            payload=_payload_for(intent),
        )
        decision = decider.classify(action)
        label = _STATUS_LABEL.get(decision.status.value, decision.status.value)
        spread[label] += 1
        print(f"  {domain:11s} {intent:28s} {label:13s} cited={len(decision.cited_rules)}")

    print(f"\nVerdict spread (context={context}):", dict(spread))


if __name__ == "__main__":
    main()
