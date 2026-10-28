"""Tests for grammar 1.2 and its round-3 review sheet (M3b-P38)."""

from __future__ import annotations

import csv
import importlib.util
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

import pytest

from src.intent_data import (
    ARCHIVE_DIR,
    GRAMMAR_PATH,
    TRAIN_1_1_PATH,
    TRAIN_PATH,
    load_examples,
    load_seed,
)

_ROOT = Path(__file__).parent.parent
CHANGED = {
    "discharge_decision",
    "referral_routing",
    "automated_expulsion",
    "learning_path_adaptation",
    "feedback_generation",
}


@pytest.fixture(scope="module")
def script() -> Any:
    sys.path.insert(0, str(_ROOT / "scripts"))
    spec = importlib.util.spec_from_file_location(
        "eval_intent_grammar_under_test", _ROOT / "scripts" / "eval_intent_grammar.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _words_of(grammar: dict[str, Any]) -> set[str]:
    """Every word generation can emit: frame patterns and lexicon fillers, not prose."""
    texts: list[str] = []
    for spec in grammar["intents"].values():
        texts += [f["pattern"] for f in spec["frames"]]
        texts += [w for fillers in spec["lexicon"].values() for w in fillers if isinstance(w, str)]
    for block in (grammar["shared"], *grammar["domains"].values()):
        texts += [w for fillers in block.values() for w in fillers if isinstance(w, str)]
    return set(re.findall(r"[a-z]+", " ".join(texts).lower()))


def test_grammar_is_1_2() -> None:
    grammar = json.loads(GRAMMAR_PATH.read_text(encoding="utf-8"))
    assert grammar["grammar_version"] == "1.2.0"
    manifest = json.loads((TRAIN_PATH.parent / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["grammar_version"] == "1.2.0"


def test_only_the_five_revised_intents_change() -> None:
    before = {e.id: e for e in load_examples(TRAIN_1_1_PATH)}
    after = {e.id: e for e in load_examples(TRAIN_PATH)}
    assert before.keys() == after.keys()
    changed = {after[i].intent for i in after if after[i] != before[i]}
    assert changed == CHANGED


def test_no_test_set_error_word_entered_the_grammar() -> None:
    new = _words_of(json.loads(GRAMMAR_PATH.read_text(encoding="utf-8"))) - _words_of(
        json.loads((ARCHIVE_DIR / "grammar_1.1.0.json").read_text(encoding="utf-8"))
    )
    path = _ROOT / "reproducibility" / "intent_errors_review.csv"
    with path.open(encoding="utf-8-sig", newline="") as f:
        rows = [r for r in csv.DictReader(f) if r["source"] in ("heldout", "scholar")]
    test_words = {w for r in rows for w in r["unseen_words"].split()}
    assert new and not new & test_words


def test_the_icu_left_the_discharge_ward_slot() -> None:
    grammar = json.loads(GRAMMAR_PATH.read_text(encoding="utf-8"))
    assert "the ICU" not in grammar["intents"]["discharge_decision"]["lexicon"]["ward"]
    assert not any("cleared to leave" in e.text for e in load_examples(TRAIN_PATH))


def test_review_sheet_is_the_seeded_sample(script: Any) -> None:
    with script.REVIEW_PATH.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    expected = script.review_sample(load_examples(TRAIN_PATH))
    assert [(r["id"], r["text"], r["change"]) for r in rows] == [
        (e.id, e.text, change) for change, e in expected
    ]
    assert Counter(r["change"] for r in rows) == dict.fromkeys(script.CHANGES, 4)
    assert load_seed("intent_review_sample_round3") == 39


def test_every_review_row_shows_its_change(script: Any) -> None:
    by_id = {e.id: e for e in load_examples(TRAIN_PATH)}
    for change, e in script.review_sample(list(by_id.values())):
        assert script.CHANGES[change](by_id[e.id])


def test_review_refuses_to_overwrite(
    script: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "round3.csv"
    path.write_text("x", encoding="utf-8")
    monkeypatch.setattr(script, "REVIEW_PATH", path)
    assert script.main(["--review"]) == 1
    assert "review in progress" in capsys.readouterr().out


def test_review_writes_twenty_rows(
    script: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "round3.csv"
    monkeypatch.setattr(script, "REVIEW_PATH", path)
    assert script.main(["--review"]) == 0
    assert len(path.read_text(encoding="utf-8-sig").splitlines()) == 21


@pytest.fixture(scope="module")
def doc(script: Any) -> dict[str, Any]:
    return json.loads(script.RESULT_PATH.read_text(encoding="utf-8"))


def test_the_decision_follows_the_rule(doc: dict[str, Any]) -> None:
    cv = doc["cv"]
    before, after = cv["grammar_1.1"]["cv_macro_f1_mean"], cv["grammar_1.2"]["cv_macro_f1_mean"]
    assert doc["decision"]["ship"] is (after >= before)
    assert doc["decision"]["mean_gain"] == pytest.approx(after - before, abs=1e-4)
    assert doc["reproduces_p34"] is True
    assert doc["protocol"]["tau"] == 0.60


def test_the_review_passed_the_label_gate(doc: dict[str, Any]) -> None:
    review = doc["review_round3"]
    assert review["n"] == 20
    assert review["label_correct"] / review["n"] >= 0.95
    assert review["natural"] + sum(review["unnatural_by_change"].values()) == review["n"]


def test_the_comparison_reproduces(script: Any, doc: dict[str, Any]) -> None:
    recomputed = script.select()
    for key in ("review_round3", "cv", "decision", "reproduces_p34", "protocol"):
        assert recomputed[key] == doc[key]


def test_a_bad_review_is_refused(script: Any, tmp_path: Path) -> None:
    path = tmp_path / "round3.csv"
    with script.REVIEW_PATH.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    rows[0]["label_correct(Y/N)"] = ""
    rows[1]["text"] = "edited"
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows[:-1])
    problems, _ = script.review_result(path, load_examples(TRAIN_PATH))
    assert any("needs label_correct" in p for p in problems)
    assert any("differs from the training set" in p for p in problems)
    assert any("19 rows, expected 20" in p for p in problems)


def test_evaluate_refuses_an_uncommitted_decision(
    script: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "intent_grammar.json"
    path.write_text(json.dumps({"heldout": None}), encoding="utf-8")
    monkeypatch.setattr(script, "RESULT_PATH", path)
    assert script.main(["--evaluate"]) == 1
    assert "commit the decision first" in capsys.readouterr().out


def test_evaluate_scores_once(
    script: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "intent_grammar.json"
    path.write_text(json.dumps({"heldout": {"n": 200}}), encoding="utf-8")
    monkeypatch.setattr(script, "RESULT_PATH", path)
    assert script.main(["--evaluate"]) == 1
    assert "scored once" in capsys.readouterr().out
