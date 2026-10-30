"""Seed the case store from ``seed_cases.json`` through the real pipeline (M4-P39).

    python -m governance_api.seed [--database-url URL] [--no-classifier]

Run from agent/. Each case is submitted as an action, so the stored decisions are
the agent's own. Free-text cases are skipped when the classifier is off.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from governance_api.schemas import ActionRequest, CaseOut
from governance_api.service import GovernanceService
from governance_api.settings import ApiSettings
from governance_api.store import CaseStore

SEED_PATH = Path(__file__).parent / "seed_cases.json"


def seed_requests(path: Path = SEED_PATH) -> list[ActionRequest]:
    """The fixture's actions, validated."""
    doc = json.loads(path.read_text(encoding="utf-8"))
    return [ActionRequest.model_validate(c) for c in doc["cases"]]


def seed(service: GovernanceService, path: Path = SEED_PATH) -> list[CaseOut]:
    """Submit every seed action the service can evaluate; return the stored cases."""
    return [
        service.create_case(r)
        for r in seed_requests(path)
        if r.text is None or service.classifier_loaded
    ]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="governance_api.seed", description=__doc__)
    parser.add_argument("--database-url", default=None)
    parser.add_argument("--no-classifier", action="store_true")
    args = parser.parse_args(argv)
    settings = ApiSettings(
        **({"database_url": args.database_url} if args.database_url else {}),
        enable_classifier=not args.no_classifier,
    )
    classifier = None
    if settings.enable_classifier:
        from src.action_classifier import ActionClassifier

        classifier = ActionClassifier()
    service = GovernanceService(settings, CaseStore(settings.database_url), classifier)
    for case in seed(service):
        conf = "" if case.intent_confidence is None else f" ({case.intent_confidence:.2f})"
        reason = case.decision.review_reason or case.decision.hold_reason or ""
        print(
            f"C{case.id:>4}  {case.domain:<10} {case.intent + conf:<34} "
            f"{case.decision.status_label:<13} {reason}"
        )
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
