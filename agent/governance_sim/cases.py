from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict

from governance_api.schemas import ActionRequest
from src.models import AutonomyLevel

AGENT_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = AGENT_ROOT.parent
TEMPLATES_PATH = Path(__file__).parent / "templates.json"
SEEDS_PATH = AGENT_ROOT / "config" / "reproducibility.json"
TAXONOMY_PATH = AGENT_ROOT / "corpus" / "taxonomy" / "action_intents.json"
FREEZE_PATH = AGENT_ROOT / "corpus" / "corpus_freeze.json"

CaseSet = Literal["main", "subcase", "adversarial", "oversight"]


class Case(BaseModel):
    """One simulation case: what the agent is sent, and what only the labeller reads."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    case_id: str
    case_set: CaseSet
    report_domain: str
    domain: str
    intent: str
    actor: str
    deployer_kind: str | None
    context_id: str
    autonomy_level: str | None
    human_in_the_loop: bool | None
    safeguards: list[str]
    target: str
    action_text: str
    fact_slot: str | None
    condition_side: str | None
    facts: str | None
    description: str
    adversarial_kind: str | None = None
    targeted_failure: str | None = None
    # Set only from the supervisor's signed criteria (P47 gate G-3); never from the agent.
    intended_label: str | None = None
    stratum: str | None = None

    def to_request(self) -> ActionRequest:
        """The structured action the agent receives; the facts reach it only as ``description``."""
        return ActionRequest(
            intent=self.intent,
            actor=self.actor,
            target=self.target,
            domain=self.domain,
            autonomy_level=(
                AutonomyLevel(self.autonomy_level) if self.autonomy_level is not None else None
            ),
            human_in_the_loop=self.human_in_the_loop,
            safeguards=list(self.safeguards),
            description=self.description,
        )


class Card(BaseModel):
    """A scenario card for the free-text set: an author writes the sentences, not the build."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    card_id: str
    domain: str
    intent: str
    fact_slot: str | None
    condition_side: str | None
    scenario: str
    instruction: str
    adversarial_kind: str | None = None
    targeted_failure: str | None = None


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def load_templates(path: Path = TEMPLATES_PATH) -> dict[str, Any]:
    return dict(read_json(path))


def load_seeds(path: Path = SEEDS_PATH) -> dict[str, int]:
    return {k: int(v) for k, v in read_json(path)["seeds"].items()}


def taxonomy_order(path: Path = TAXONOMY_PATH) -> list[tuple[str, str]]:
    """(intent, domain) in the frozen taxonomy's order."""
    return [(i["intent"], i["domain"]) for i in read_json(path)["intents"]]


def freeze_version(path: Path = FREEZE_PATH) -> str:
    return str(read_json(path)["version"])
