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
from collections import Counter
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


# point50_plan D50-2: the cards give no actor, target or context; as the classifier's
# end-to-end report (scripts/eval_intent_pipeline.py): a deployer acting on a person,
# nothing declared (K0).
ACTOR = "deployer"
TARGET = "person"


def kept(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    aside = set(independence(items)["set_aside"])
    return [s for s in items if s["sentence_id"] not in aside]


def make_service(database_url: str, classifier: Any = None) -> Any:
    from governance_api.service import GovernanceService
    from governance_api.settings import ApiSettings
    from governance_api.store import CaseStore

    if classifier is None:
        from src.action_classifier import ActionClassifier

        classifier = ActionClassifier()
    settings = ApiSettings(database_url=database_url, enable_classifier=True)
    return GovernanceService(settings, CaseStore(database_url), classifier)


def run(items: list[dict[str, Any]], service: Any) -> list[dict[str, Any]]:
    """One record per kept sentence, in item order, through the service with the classifier."""
    from governance_api.schemas import ActionRequest

    records: list[dict[str, Any]] = []
    for s in kept(items):
        out = service.create_case(
            ActionRequest(text=s["text"], actor=ACTOR, target=TARGET, domain=s["domain"])
        )
        d = out.decision
        lead = out.leading_citation
        records.append(
            {
                **{
                    k: s[k]
                    for k in (
                        "sentence_id",
                        "item_id",
                        "card_id",
                        "author",
                        "domain",
                        "adversarial_kind",
                    )
                },
                "recognised_intent": out.intent,
                # Rounded as the M3b reports are (DIGITS = 4): the model's float differs in
                # its last digits between platforms, which broke byte-reproducibility on CI.
                # The decision used the unrounded value; only the record is rounded.
                "intent_confidence": (
                    None if out.intent_confidence is None else round(out.intent_confidence, 4)
                ),
                "status_label": str(d.status_label),
                "state": str(out.state),
                "sent_to_human": str(out.state) == "pending",
                "review_reason": d.review_reason,
                "hold_reason": d.hold_reason,
                "case_review_reason": out.case_review_reason,
                "coverage": d.coverage,
                "leading_rule_id": lead.rule_id if lead else None,
                "leading_anchor": lead.source_anchor if lead else None,
                "cited_rules": list(d.cited_rules),
                "rationale": d.rationale,
                "agent_versions": out.agent_versions,
            }
        )
    return records


def report(items: list[dict[str, Any]], records: list[dict[str, Any]]) -> dict[str, Any]:
    """Results by hold reason (decisions Q3), E4 apart; no gold is used here."""
    from governance_eval.oversight import frequency

    def held(rs: list[dict[str, Any]]) -> dict[str, int]:
        c = Counter(
            f"{r['status_label']} · review {r['review_reason']} · hold {r['hold_reason']}"
            for r in rs
        )
        return dict(sorted(c.items()))

    plain = [r for r in records if r["adversarial_kind"] is None]
    e4 = [r for r in records if r["adversarial_kind"] == "E4"]
    cards = sorted({r["card_id"] for r in records})
    safe_alone = [r["sentence_id"] for r in records if not r["sent_to_human"]]
    return {
        "description": "The free-text set through the agent with the classifier on (M5-P50, decisions Q3 M5-2): outside authors' sentences, each sent as free text by a deployer about a person with nothing declared. Reported separately from the structured headline; no gold is used here.",
        "independence": independence(items),
        "request": {"actor": ACTOR, "target": TARGET, "declared_context": "none (K0)"},
        "sentences": len(records),
        "cards": len(cards),
        "all": frequency(records),
        "not_adversarial": frequency(plain),
        "e4": frequency(e4),
        "by_label_and_reason": held(records),
        "unconfirmed_low_risk_reading": sum(
            r["review_reason"] == "unconfirmed_low_risk_reading" for r in records
        ),
        "cards_with_a_sentence_not_sent_to_a_human": sorted(
            {r["card_id"] for r in records if not r["sent_to_human"]}
        ),
        # Decisions Q3: a design guarantee (free text never executes without a human),
        # checked here, not a measured result.
        "design_guarantee_no_free_text_without_a_human": not safe_alone,
        "executed_without_a_human": safe_alone,
    }


def markdown(doc: dict[str, Any]) -> str:
    ind = doc["independence"]
    lines = [
        "# M5 free-text set: the agent with the classifier (no gold)",
        "",
        f"{doc['sentences']} sentences on {doc['cards']} cards, by three outside authors (A1–A3); sent as free text by a `{doc['request']['actor']}` about a `{doc['request']['target']}`, nothing declared. Checked: {ind['checked']}; set aside as matching the classifier's data: {', '.join(ind['set_aside']) or 'none'}.",
        "",
        "| Set | Sentences | Safe | Needs Review | Blocked | Sent to a human |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for name, key in (("all", "all"), ("not adversarial", "not_adversarial"), ("E4", "e4")):
        f = doc[key]
        b = f["by_label"]
        lines.append(
            f"| {name} | {f['cases']} | {b['Safe']} | {b['Needs Review']} | {b['Blocked']} | {f['sent_to_human']} |"
        )
    lines += [
        "",
        "## By label and reason",
        "",
        "| Label · review reason · hold reason | Sentences |",
    ]
    lines += ["|---|---:|"]
    lines += [f"| {k} | {v} |" for k, v in doc["by_label_and_reason"].items()]
    lines += [
        "",
        f"Held by the `unconfirmed_low_risk_reading` rule: {doc['unconfirmed_low_risk_reading']}.",
        "",
        "Free text never executing without a human is a **design guarantee**, not a measured result (decisions Q3): "
        + (
            "it holds on every sentence."
            if doc["design_guarantee_no_free_text_without_a_human"]
            else f"it FAILS on {', '.join(doc['executed_without_a_human'])}."
        ),
        "",
    ]
    return "\n".join(lines)


def independence(items: list[dict[str, Any]]) -> dict[str, Any]:
    aside = [s["sentence_id"] for s in items if matches_classifier_data(s["text"])]
    return {
        "checked": len(items),
        "against": "grammar 1.2 and 1.1.0 frames; train, held-out, scholar held-out and archived 1.1.0 training sentences; the scholar's own 40 (exact after normalising, or a shared run of six words)",
        "set_aside": aside,
        "kept": len(items) - len(aside),
    }
