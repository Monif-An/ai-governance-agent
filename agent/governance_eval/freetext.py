"""The free-text set (M5-P50, decisions Q3 M5-2): the authors' sentences, checked and run.

Each card was given to one author (A1-A3), who wrote one or two sentences for it. Every
sentence becomes one item, ``S-<card>-<n>`` (``S-EDU-01-1`` for the first sentence on
CARD-EDU-01), with its card, author and domain kept.

Independence (M5Next §5 rule 3, decisions Q3): no sentence may come from the classifier's
grammar (either version) or its training, held-out or scholar test sets. A sentence that
matches one, exactly after normalising or by sharing a run of six words, is set aside and
reported; it is never reworded or replaced (point50_plan D50-4).
"""

from __future__ import annotations

import csv
import json
import random
import re
from functools import cache
from typing import Any

from governance_eval import labels
from governance_sim.cases import AGENT_ROOT, load_seeds
from governance_sim.worksheets import COLUMNS, EXPERTS, SECOND, _csv

INTENTS = AGENT_ROOT / "corpus" / "intents"
NGRAM = 6
CARDS = AGENT_ROOT / "reproducibility" / "simulation" / "freetext_cards.jsonl"


def sentence_id(card_id: str, n: int) -> str:
    return f"S-{card_id.removeprefix('CARD-')}-{n}"


def sentences(issued: dict[str, bytes], key: dict[str, Any]) -> list[dict[str, Any]]:
    """Every sentence the authors returned, in card order."""
    returned = labels.returned_freetext(issued)
    cards = {
        c["card_id"]: c
        for c in (json.loads(line) for line in CARDS.read_text(encoding="utf-8").splitlines())
    }
    out: list[dict[str, Any]] = []
    for item_id, k in key["freetext"].items():
        card = cards[k["card_id"]]
        for n, text in enumerate(returned[k["author"]][item_id], 1):
            out.append(
                {
                    "sentence_id": sentence_id(card["card_id"], n),
                    "item_id": item_id,
                    "card_id": card["card_id"],
                    "author": k["author"],
                    "domain": card["domain"],
                    "card_intent": card["intent"],
                    "adversarial_kind": card["adversarial_kind"],
                    "text": text,
                }
            )
    return out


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


@cache
def reference() -> tuple[frozenset[str], frozenset[tuple[str, ...]]]:
    texts = _reference_sentences()
    grams: set[tuple[str, ...]] = set()
    for t in texts:
        grams |= _ngrams(t)
    return frozenset(" ".join(_words(t)) for t in texts), frozenset(grams)


def matches_classifier_data(text: str) -> bool:
    exact, grams = reference()
    return " ".join(_words(text)) in exact or bool(_ngrams(text) & grams)


SHEET_COLUMNS = (
    "item_id",
    "domain",
    "sentence",
    *COLUMNS[COLUMNS.index("a_kind_of_system") :],
)


def labelling_sheet(who: str) -> str:
    return f"Point50_Labelling_FreeText_{who}.csv"


def labelling_sheets(items: list[dict[str, Any]]) -> tuple[dict[str, bytes], dict[str, Any]]:
    """(sheet name -> CSV, item key): every kept sentence, for the labellers (Q5.3, guide §7).

    A labeller sees the sentence and its domain only, the input the agent gets
    (point50_plan D50-5): not the card, its intent or its facts. Items are numbered F-001…
    in a shuffled order (seed ``simulation_gold_sample``, as the worksheets); the key from
    item id to sentence stays in the reproducibility folder. The expert of each domain gets
    that domain's items, the second labeller all of them.
    """
    aside = set(independence(items)["set_aside"])
    kept = [s for s in items if s["sentence_id"] not in aside]
    random.Random(load_seeds()["simulation_gold_sample"]).shuffle(kept)
    key: dict[str, Any] = {"items": {}}
    rows: list[list[str]] = []
    for n, s in enumerate(kept, 1):
        item_id = f"F-{n:03d}"
        key["items"][item_id] = {"sentence_id": s["sentence_id"], "domain": s["domain"]}
        rows.append([item_id, s["domain"], s["text"], *[""] * (len(SHEET_COLUMNS) - 3)])
    sheets = {labelling_sheet(SECOND): _csv(rows, SHEET_COLUMNS)}
    for domain, expert in EXPERTS.items():
        sheets[labelling_sheet(expert)] = _csv([r for r in rows if r[1] == domain], SHEET_COLUMNS)
    key["counts"] = {
        "items": len(kept),
        "set_aside": sorted(aside),
        **{who: len(labels.rows(data)[1]) for who, data in sheets.items()},
    }
    return sheets, key


def independence(items: list[dict[str, Any]]) -> dict[str, Any]:
    aside = [s["sentence_id"] for s in items if matches_classifier_data(s["text"])]
    return {
        "checked": len(items),
        "against": "grammar 1.2 and 1.1.0 frames; train, held-out, scholar held-out and archived 1.1.0 training sentences; the scholar's own 40 (exact after normalising, or a shared run of six words)",
        "set_aside": aside,
        "kept": len(items) - len(aside),
    }
