"""The M5 generator must not agree with the agent by construction (M5Next §5 rules 2-3).

1. It never reads the agent's applicability tables or practice matrix, never imports the
   rule or decision engine or the API service, and never runs the agent.
2. None of its sentences comes from the classifier's grammar or test sets.
Each guard is shown to bite.
"""

from __future__ import annotations

import csv
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

from governance_sim import generate
from governance_sim.cases import AGENT_ROOT, load_templates

PACKAGE = AGENT_ROOT / "governance_sim"
FORBIDDEN = (
    "system_kinds",
    "act_scope",
    "intent_practices",
    "rule_engine",
    "decision_engine",
    "RuleEngine",
    "DecisionEngine",
    "PolicyLoader",
    "GovernanceService",
    "governance_api.service",
    "governance_api.app",
    "TestClient",
    "create_app",
)
ENGINE_MODULES = (
    "src.system_kinds",
    "src.rule_engine",
    "src.decision_engine",
    "src.policy_loader",
    "src.explainer",
    "governance_api.service",
    "governance_api.app",
)
INTENTS = AGENT_ROOT / "corpus" / "intents"
NGRAM = 6


def forbidden_hits(text: str) -> list[str]:
    return [token for token in FORBIDDEN if token in text]


def _package_sources() -> dict[str, str]:
    files = sorted(PACKAGE.glob("*.py")) + [PACKAGE / "templates.json", PACKAGE / "readings.json"]
    return {p.name: p.read_text(encoding="utf-8") for p in files}


def test_package_never_names_the_agents_tables_or_engine():
    hits = {name: forbidden_hits(text) for name, text in _package_sources().items()}
    assert not any(hits.values()), hits


def test_the_scan_bites():
    assert forbidden_hits("from src.system_kinds import kind_of") == ["system_kinds"]
    assert forbidden_hits("json.load(open('corpus/taxonomy/act_scope.json'))") == ["act_scope"]
    assert forbidden_hits("svc = GovernanceService(settings)") == ["GovernanceService"]


def test_importing_the_package_loads_no_engine_module():
    code = (
        "import sys, governance_sim.generate, governance_sim.worksheets, "
        "governance_sim.__main__; "
        f"print([m for m in {ENGINE_MODULES!r} if m in sys.modules])"
    )
    out = subprocess.run(
        [sys.executable, "-c", code], cwd=AGENT_ROOT, capture_output=True, text=True, check=True
    )
    assert out.stdout.strip() == "[]"


def _words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


def _ngrams(text: str) -> set[tuple[str, ...]]:
    w = _words(text)
    return {tuple(w[i : i + NGRAM]) for i in range(len(w) - NGRAM + 1)}


def _reference_sentences() -> list[str]:
    texts: list[str] = []
    for path in (
        INTENTS / "train.jsonl",
        INTENTS / "heldout.jsonl",
        INTENTS / "heldout_scholar.jsonl",
        INTENTS / "archive" / "train_1.1.0.jsonl",
    ):
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                texts.append(json.loads(line)["text"])
    with (INTENTS / "P32_Scholar_Own_40_sentences.csv").open(encoding="utf-8-sig") as f:
        texts += [row["your_sentence"] for row in csv.DictReader(f)]
    for path in (INTENTS / "grammar.json", INTENTS / "archive" / "grammar_1.1.0.json"):
        grammar = json.loads(path.read_text(encoding="utf-8"))
        for spec in grammar["intents"].values():
            texts += [frame["pattern"] for frame in spec.get("frames", [])]
    return texts


def _simulation_sentences() -> list[str]:
    tpl = load_templates()
    out = [tpl["no_facts_text"], tpl["freetext_instruction"]]
    out += [s for kinds in tpl["deployer_kinds"].values() for s in kinds.values()]
    for a in tpl["actions"].values():
        out.append(a["action_text"])
        out += [f["text"] for f in a["facts"] if f["text"]]
        out += [a["oversight_fact"]] if "oversight_fact" in a else []
    for adv in tpl["adversarial"]:
        out += [adv[k] for k in ("action_text", "fact_text") if adv.get(k)]
    out += [c["instruction"] for c in tpl["freetext_adversarial"]]
    out += [c.scenario for c in generate.build()["freetext_cards"]]  # type: ignore[union-attr]
    return out


@pytest.fixture(scope="module")
def reference():
    texts = _reference_sentences()
    exact = {" ".join(_words(t)) for t in texts}
    grams: set[tuple[str, ...]] = set()
    for t in texts:
        grams |= _ngrams(t)
    return exact, grams


def contaminated(sentence: str, reference) -> bool:
    exact, grams = reference
    return " ".join(_words(sentence)) in exact or bool(_ngrams(sentence) & grams)


def test_reference_sets_are_loaded(reference):
    exact, grams = reference
    assert len(exact) > 7_000 and len(grams) > 10_000


def test_no_simulation_sentence_comes_from_the_classifiers_data(reference):
    hits = [s for s in _simulation_sentences() if contaminated(s, reference)]
    assert hits == []


def test_the_decontamination_check_bites(reference):
    first = json.loads((INTENTS / "heldout.jsonl").read_text(encoding="utf-8").splitlines()[0])
    assert contaminated(first["text"], reference)
    assert contaminated("Note: " + first["text"].upper(), reference)
    train = json.loads((INTENTS / "train.jsonl").read_text(encoding="utf-8").splitlines()[5])
    assert contaminated(train["text"], reference)
    assert not contaminated(
        "A wholly new sentence about a ward that nobody has written.", reference
    )


def test_package_files_exist():
    assert Path(PACKAGE / "templates.json").is_file()
