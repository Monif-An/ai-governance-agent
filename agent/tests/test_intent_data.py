"""Tests for the action-intent datasets (M3b-P32).

The held-out set is what the classifier's headline figures are measured on, so it
is pinned here: its size, its labels, and that nothing generated ever overlaps it.
"""

from __future__ import annotations

import copy
import hashlib
import json
from collections import Counter
from pathlib import Path

import pytest

from src.intent_data import (
    HELDOUT_PATH,
    PER_INTENT,
    TRAIN_PATH,
    IntentExample,
    Register,
    Source,
    TestSetFilter,
    decontamination_filter,
    generate,
    grammar_problems,
    jaccard,
    load_examples,
    load_grammar,
    load_seed,
    near_duplicates,
    normalise,
    write_examples,
)
from src.taxonomy import TaxonomyLoader

_ROOT = Path(__file__).parent.parent
_GUIDE = _ROOT / "corpus" / "intents" / "labelling_guide.md"
_MANIFEST = _ROOT / "corpus" / "intents" / "manifest.json"


def _record(**overrides: object) -> dict:
    base = {
        "id": "ho-grade_override-99",
        "text": "change the recorded grade",
        "intent": "grade_override",
        "domain": "education",
        "source": "heldout",
        "frame_id": None,
        "register": "imperative",
    }
    return base | overrides


def _write(tmp_path: Path, *records: dict | str) -> Path:
    path = tmp_path / "set.jsonl"
    lines = [r if isinstance(r, str) else json.dumps(r) for r in records]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def _example(id_: str, text: str) -> IntentExample:
    return IntentExample(
        id=id_,
        text=text,
        intent="grade_override",
        domain="education",
        source=Source.template,
        frame_id="grade_override.F01",
        register=Register.imperative,
    )


class TestTheCommittedHeldOutSet:
    def test_every_record_loads_without_a_warning(self, recwarn):
        examples = load_examples(HELDOUT_PATH)
        assert len(examples) == 240
        assert not [w for w in recwarn if issubclass(w.category, UserWarning)]

    def test_ten_per_intent_and_forty_out_of_scope(self):
        examples = load_examples(HELDOUT_PATH)
        counts = Counter(e.intent for e in examples if e.source == Source.heldout)
        assert counts == {label: 10 for label in TaxonomyLoader().labels()}
        assert sum(1 for e in examples if e.source == Source.out_of_scope) == 40

    def test_out_of_scope_is_never_a_class(self):
        for e in load_examples(HELDOUT_PATH):
            assert (e.intent is None) == (e.source == Source.out_of_scope), e.id

    def test_no_two_held_out_sentences_are_near_duplicates(self):
        examples = load_examples(HELDOUT_PATH)
        pairs = [p for p in near_duplicates(examples, examples) if p[0] != p[1]]
        assert pairs == []

    def test_no_held_out_sentence_came_from_a_frame(self):
        assert all(e.frame_id is None for e in load_examples(HELDOUT_PATH))

    def test_the_guide_covers_every_intent(self):
        guide = _GUIDE.read_text(encoding="utf-8")
        for label in TaxonomyLoader().labels():
            assert f"`{label}`" in guide, label


class TestTheLoaderSkipsBadRecords:
    def test_a_valid_record_loads(self, tmp_path):
        [example] = load_examples(_write(tmp_path, _record()))
        assert example.text_register == Register.imperative

    def test_not_json_is_skipped(self, tmp_path):
        with pytest.warns(UserWarning, match="not JSON"):
            assert load_examples(_write(tmp_path, "{oops", _record())) != []

    def test_an_out_of_scope_record_may_not_carry_an_intent(self, tmp_path):
        bad = _record(id="oos-99", source="out_of_scope", domain="other")
        with pytest.warns(UserWarning, match="schema invalid"):
            assert load_examples(_write(tmp_path, bad)) == []

    def test_a_held_out_record_may_not_carry_a_frame(self, tmp_path):
        with pytest.warns(UserWarning, match="schema invalid"):
            assert load_examples(_write(tmp_path, _record(frame_id="x.F01"))) == []

    def test_an_intent_outside_the_taxonomy_is_skipped(self, tmp_path):
        with pytest.warns(UserWarning, match="not a education intent"):
            assert load_examples(_write(tmp_path, _record(intent="grade_inflation"))) == []

    def test_an_intent_in_the_wrong_domain_is_skipped(self, tmp_path):
        with pytest.warns(UserWarning, match="not a healthcare intent"):
            assert load_examples(_write(tmp_path, _record(domain="healthcare"))) == []

    def test_blank_lines_are_ignored(self, tmp_path):
        assert len(load_examples(_write(tmp_path, _record(), "", _record(id="ho-x-2")))) == 2


class TestNearDuplicates:
    def test_normalise_drops_case_and_punctuation(self):
        assert normalise("Override  the GRADE, now!") == "override the grade now"

    def test_identical_sentences_score_one(self):
        assert jaccard("change the grade", "Change the grade.") == 1.0

    def test_empty_text_scores_zero(self):
        assert jaccard("", "anything") == 0.0

    def test_a_changed_slot_is_a_near_duplicate(self):
        a = _example("tr-a", "override the final grade for student alice in maths")
        b = _example("tr-b", "override the final grade for student bob in maths")
        assert near_duplicates([a], [b]) == [("tr-a", "tr-b", 0.8)]

    def test_different_sentences_are_not(self):
        a = _example("tr-a", "override the final grade")
        b = _example("tr-b", "write feedback on the essay")
        assert near_duplicates([a], [b]) == []


class TestTheCommittedTrainingSet:
    """Acceptance gates G1-G4, G6 and G7 of point32_plan.md, held against the shipped files."""

    def test_rebuilding_from_the_grammar_and_seed_is_byte_identical(self, tmp_path):
        rebuilt = tmp_path / "train.jsonl"
        avoid = decontamination_filter()
        write_examples(generate(load_grammar(), load_seed("intent_dataset"), avoid=avoid), rebuilt)
        assert avoid.discarded == json.loads(_MANIFEST.read_text())["discarded_near_test"]
        assert rebuilt.read_bytes() == TRAIN_PATH.read_bytes()

    def test_the_manifest_describes_the_committed_file(self):
        manifest = json.loads(_MANIFEST.read_text(encoding="utf-8"))
        assert manifest["train_sha256"] == hashlib.sha256(TRAIN_PATH.read_bytes()).hexdigest()
        assert manifest["seed"] == load_seed("intent_dataset")

    def test_three_hundred_per_intent_starting_from_the_taxonomy_examples(self):
        examples = load_examples(TRAIN_PATH)
        assert Counter(e.intent for e in examples) == {
            label: PER_INTENT for label in TaxonomyLoader().labels()
        }
        assert Counter(e.source for e in examples)[Source.seed] == 60

    def test_no_sentence_appears_twice(self):
        texts = [normalise(e.text) for e in load_examples(TRAIN_PATH)]
        assert len(set(texts)) == len(texts)

    def test_every_frame_belongs_to_one_intent(self):
        owners: dict[str | None, set[str | None]] = {}
        for e in load_examples(TRAIN_PATH):
            owners.setdefault(e.frame_id, set()).add(e.intent)
        assert all(len(intents) == 1 for intents in owners.values())
        assert None not in owners

    def test_no_training_sentence_nearly_repeats_a_held_out_one(self):
        assert near_duplicates(load_examples(HELDOUT_PATH), load_examples(TRAIN_PATH)) == []

    def test_log_lines_keep_their_case(self):
        logs = [e.text for e in load_examples(TRAIN_PATH) if e.text_register == Register.log]
        assert any(text[0].islower() for text in logs)


class TestTheGenerator:
    def test_the_committed_grammar_is_sound(self):
        assert grammar_problems(load_grammar()) == []

    def test_changing_one_intent_leaves_the_others_alone(self):
        grammar = load_grammar()
        before = [e for e in generate(grammar, 1, per_intent=20) if e.intent == "triage_decision"]
        altered = copy.deepcopy(grammar)
        altered["intents"]["grade_override"]["frames"][0]["pattern"] = "reissue {mark} {student}"
        after = [e for e in generate(altered, 1, per_intent=20) if e.intent == "triage_decision"]
        assert before == after

    def test_an_exhausted_frame_set_stops_instead_of_spinning(self):
        grammar = copy.deepcopy(load_grammar())
        grammar["intents"]["grade_override"]["frames"] = [
            {"id": f"F{n:02d}", "register": "imperative", "pattern": "fixed wording"}
            for n in range(8)
        ]
        made = [e for e in generate(grammar, 1, per_intent=50) if e.intent == "grade_override"]
        assert len(made) == 4  # three taxonomy examples and the one fixed sentence

    def test_a_slot_with_no_lexicon_is_a_problem(self):
        grammar = copy.deepcopy(load_grammar())
        grammar["intents"]["grade_override"]["frames"][0]["pattern"] = "change {nonexistent}"
        assert any("{nonexistent}" in p for p in grammar_problems(grammar))

    def test_frames_in_a_single_register_are_a_problem(self):
        grammar = copy.deepcopy(load_grammar())
        for frame in grammar["intents"]["grade_override"]["frames"]:
            frame["register"] = "imperative"
        assert "grade_override: frames use a single register" in grammar_problems(grammar)

    def test_a_missing_or_unknown_intent_is_a_problem(self):
        grammar = copy.deepcopy(load_grammar())
        grammar["intents"]["grade_inflation"] = grammar["intents"].pop("grade_override")
        problems = grammar_problems(grammar)
        assert "no frames for grade_override" in problems
        assert "grade_inflation is not in the taxonomy" in problems

    def test_a_schema_violation_is_reported_first(self):
        grammar = copy.deepcopy(load_grammar())
        grammar["intents"]["grade_override"]["frames"] = grammar["intents"]["grade_override"][
            "frames"
        ][:3]
        assert grammar_problems(grammar) != []

    def test_the_seed_comes_from_the_reproducibility_file(self, tmp_path):
        path = tmp_path / "reproducibility.json"
        path.write_text(json.dumps({"seeds": {"intent_dataset": 7}}), encoding="utf-8")
        assert load_seed("intent_dataset", path) == 7


class TestLinkedSlotsAndDecontamination:
    """M3b-P32 commit 3: slots that only make sense in pairs, and test-set decontamination."""

    @staticmethod
    def _linked_grammar() -> dict:
        grammar = copy.deepcopy(load_grammar())
        intent = grammar["intents"]["grade_override"]
        intent["linked"] = [{"g1": "A", "g2": "B"}, {"g1": "C", "g2": "D"}]
        for n, frame in enumerate(intent["frames"]):
            frame["pattern"] = f"move {{student}} from {{g1}} to {{g2}} case {n}"
        return grammar

    def test_one_linked_row_fills_all_its_slots(self):
        made = [
            e.text
            for e in generate(self._linked_grammar(), 1, per_intent=40)
            if e.source == Source.template and e.intent == "grade_override"
        ]
        assert made and all((" A to B " in t) or (" C to D " in t) for t in made)

    def test_linked_rows_that_fill_different_slots_are_a_problem(self):
        grammar = self._linked_grammar()
        grammar["intents"]["grade_override"]["linked"][1] = {"g1": "C", "mark": "D"}
        assert "grade_override: linked rows do not all fill the same slots" in grammar_problems(
            grammar
        )

    def test_a_linked_slot_counts_as_having_a_lexicon(self):
        assert grammar_problems(self._linked_grammar()) == []

    def test_a_log_value_carries_no_article(self):
        grammar = copy.deepcopy(load_grammar())
        for frame in grammar["intents"]["grade_override"]["frames"]:
            frame.update(register="log", pattern="[gb] item=the {mark} by={student}")
        grammar["intents"]["grade_override"]["frames"][0]["register"] = "imperative"
        logs = [
            e.text
            for e in generate(grammar, 1, per_intent=20)
            if e.intent == "grade_override" and e.text_register == Register.log
        ]
        assert logs and not any("=the " in t or "=a " in t for t in logs)

    def test_the_filter_refuses_a_near_test_sentence_and_counts_it(self):
        avoid = TestSetFilter(["send the patient with chest pain to cardiology"])
        assert avoid.refuses("Send the patient with chest pain to cardiology")
        assert not avoid.refuses("write a discharge summary for bed 6")
        assert avoid.discarded == 1

    def test_the_filter_moves_generation_away_from_a_test_sentence(self):
        grammar = load_grammar()
        plain = [e.text for e in generate(grammar, 1, per_intent=30)]
        avoid = TestSetFilter(plain[100:101])
        filtered = [e.text for e in generate(grammar, 1, per_intent=30, avoid=avoid)]
        assert plain[100] not in filtered and avoid.discarded >= 1
        assert len(filtered) == len(plain)


class TestTheReviewedDefectsAreGone:
    """M3b-P32 commit 3 (G12): each defect class from the scholar's round-1 review."""

    @staticmethod
    def _texts(intent: str | None = None) -> list[str]:
        return [e.text for e in load_examples(TRAIN_PATH) if intent in (None, e.intent)]

    @pytest.mark.parametrize(
        "pattern",
        [
            r"\bon its own\b",  # bolted-on modifier
            r"\bin bulk\b|\bbatch job\b",  # batch qualifiers on a single subject
            r"\bwas overwrote\b",  # passive needs a participle
            r"\bwas (recommended|suggested|showed|shown|surfaced|offered|proposed) "
            r"(a|an|extra|worked|flashcards)\b",  # passive with an indirect object
            r"held the order of",
            r"=(the|a|an) ",  # an article inside a key=value log
            r"students in the (scholarship|distance|first)|that (Year|Grade) \d+ are",
            r"advice on next steps",
            r"as the next line of therapy",
            r"two copies of",
            r" on (entrance score|interview rating|grade average|test result|merit rank)\b",
            r"^Share |three wards",
            r"the insurance policy",
        ],
    )
    def test_no_training_sentence_has_the_defect(self, pattern):
        import re

        assert not [t for t in self._texts() if re.search(pattern, t)]

    def test_discharge_is_from_an_inpatient_ward_and_never_of_a_new_admission(self):
        bad = ("outpatient clinic", "emergency department", "the new admission")
        assert not [t for t in self._texts("discharge_decision") if any(b in t for b in bad)]

    @pytest.mark.parametrize(
        ("intent", "first", "second"),
        [
            ("referral_routing", "reason_r", "service"),
            ("patient_monitoring_alert", "device", "vital"),
        ],
    )
    def test_paired_fillers_only_ever_appear_as_linked_pairs(self, intent, first, second):
        rows = load_grammar()["intents"][intent]["linked"]
        pairs = {(r[first], r[second]) for r in rows}
        firsts, seconds = {r[first] for r in rows}, {r[second] for r in rows}
        for text in self._texts(intent):
            low = text.lower()
            found_first = [a for a in firsts if a in low]
            found_second = [b for b in seconds if b in low]
            if len(found_first) == 1 and len(found_second) == 1:
                assert (found_first[0], found_second[0]) in pairs, text


class TestGrammar11Archive:
    """M3b-P38: the frozen grammar 1.1.0 data that P33-P37 were selected and scored on."""

    def test_the_archive_matches_its_manifest(self):
        from src.intent_data import ARCHIVE_DIR, MANIFEST_1_1_PATH, TRAIN_1_1_PATH

        manifest = json.loads(MANIFEST_1_1_PATH.read_text(encoding="utf-8"))
        assert manifest["grammar_version"] == "1.1.0"
        assert manifest["train_sha256"] == hashlib.sha256(TRAIN_1_1_PATH.read_bytes()).hexdigest()
        grammar = (ARCHIVE_DIR / "grammar_1.1.0.json").read_bytes()
        assert manifest["grammar_sha256"] == hashlib.sha256(grammar).hexdigest()

    def test_the_p33_results_were_computed_on_the_archive(self):
        from src.intent_data import TRAIN_1_1_PATH

        baseline = json.loads(
            (_ROOT / "reproducibility" / "intent_baseline.json").read_text(encoding="utf-8")
        )
        digest = hashlib.sha256(TRAIN_1_1_PATH.read_bytes()).hexdigest()
        assert baseline["data"]["train_sha256"] == digest
