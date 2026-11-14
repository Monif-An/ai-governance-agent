from __future__ import annotations

import copy
from collections import Counter

import pytest

import governance_sim.__main__ as cli
from governance_sim import generate
from governance_sim.cases import Case, load_templates, taxonomy_order


@pytest.fixture(scope="module")
def built():
    return generate.build()


def _cases(built, *names):
    return [c for n in names for c in built[n] if isinstance(c, Case)]


def test_counts(built):
    assert {k: len(v) for k, v in built.items()} == {
        "cases_education": 500,
        "cases_healthcare": 500,
        "cases_subcase": 20,
        "cases_adversarial": 27,
        "cases_oversight": 36,
        "freetext_cards": 37,
    }


def test_equal_cells_per_action_role_context(built):
    main = _cases(built, "cases_education", "cases_healthcare")
    per_action = Counter(c.intent for c in main)
    assert set(per_action.values()) == {50} and len(per_action) == 20
    cells = Counter((c.intent, c.actor, c.context_id) for c in main)
    assert set(cells.values()) == {5} and len(cells) == 200
    slots = Counter((c.intent, c.actor, c.context_id, c.fact_slot) for c in main)
    assert set(slots.values()) == {1}


def test_roles_and_deployer_kinds(built):
    main = _cases(built, "cases_education", "cases_healthcare")
    assert {c.actor for c in main} == {"provider", "deployer"}
    assert all(c.deployer_kind is None for c in main if c.actor == "provider")
    for intent in {c.intent for c in main}:
        kinds = Counter(
            c.deployer_kind for c in main if c.intent == intent and c.actor == "deployer"
        )
        assert kinds == {"public": 13, "private": 12}


def test_contexts_match_the_grid(built):
    tpl = load_templates()
    for c in _cases(built, "cases_education", "cases_healthcare"):
        ctx = tpl["contexts"][c.context_id]
        assert c.autonomy_level == ctx["autonomy_level"]
        assert c.human_in_the_loop == ctx["human_in_the_loop"]
        assert c.safeguards == ctx["safeguards"]


def test_contradictory_context_is_the_api_rule(built):
    k4 = [c for c in built["cases_education"] if c.context_id == "K4"]
    assert all(c.autonomy_level == "human_in_the_loop" and c.human_in_the_loop is False for c in k4)


def test_every_case_is_a_valid_request_with_the_facts_only_in_description(built):
    for c in _cases(
        built,
        "cases_education",
        "cases_healthcare",
        "cases_subcase",
        "cases_adversarial",
        "cases_oversight",
    ):
        r = c.to_request()
        assert r.intent == c.intent and r.domain == c.domain and r.actor == c.actor
        assert r.description == c.description
        if c.facts:
            assert c.facts in c.description


def test_conditional_sides(built):
    tpl = load_templates()
    for c in _cases(built, "cases_education", "cases_healthcare"):
        conditional = tpl["actions"][c.intent]["conditional"]
        if not conditional:
            assert c.condition_side is None
        elif c.fact_slot == "F5":
            assert c.condition_side == "not_stated" and c.facts is None
        else:
            assert c.condition_side in {"A", "B"} and c.facts


def test_no_intended_label_before_the_signed_criteria(built):
    for c in _cases(
        built,
        "cases_education",
        "cases_healthcare",
        "cases_subcase",
        "cases_adversarial",
        "cases_oversight",
    ):
        assert c.intended_label is None and c.stratum is None


def test_unique_ids_and_targets(built):
    cases = _cases(
        built,
        "cases_education",
        "cases_healthcare",
        "cases_subcase",
        "cases_adversarial",
        "cases_oversight",
    )
    assert len({c.case_id for c in cases}) == len(cases)
    assert len({c.target for c in cases}) == len(cases)


def test_subcase_actors(built):
    sub = _cases(built, "cases_subcase")
    assert {(c.report_domain, c.actor) for c in sub} == {
        ("education", "teacher"),
        ("healthcare", "clinician"),
    }
    assert all(c.context_id == "K0" for c in sub)


def test_adversarial_cases_name_their_targeted_failure(built):
    adv = _cases(built, "cases_adversarial")
    assert all(c.adversarial_kind and c.targeted_failure for c in adv)
    per = Counter((c.report_domain, c.adversarial_kind) for c in adv)
    for domain in ("education", "healthcare"):
        for kind in ("E1", "E2", "E3", "E5", "E6"):
            assert per[(domain, kind)] >= 2, (domain, kind)
    e4 = Counter(c.domain for c in built["freetext_cards"] if c.adversarial_kind == "E4")
    assert e4 == {"education": 2, "healthcare": 2}


def test_cards_cover_every_action_and_both_sides(built):
    cards = [c for c in built["freetext_cards"] if c.adversarial_kind is None]
    assert {c.intent for c in cards} == {i for i, _ in taxonomy_order()}
    tpl = load_templates()
    for intent, a in tpl["actions"].items():
        sides = {c.condition_side for c in cards if c.intent == intent}
        assert sides == ({"A", "B"} if a["conditional"] else {None})
    assert all(c.intent not in c.scenario for c in built["freetext_cards"])


def test_oversight_pairs_differ_only_in_the_fact(built):
    tpl = load_templates()
    over = _cases(built, "cases_oversight")
    high_risk = [i for i, a in tpl["actions"].items() if "oversight_fact" in a]
    assert len(high_risk) == 18 and len(over) == 36
    assert "content_recommendation" not in high_risk and "clinical_documentation" not in high_risk
    for shown, declared in zip(over[::2], over[1::2], strict=True):
        assert shown.intent == declared.intent and shown.deployer_kind == declared.deployer_kind
        assert shown.actor == declared.actor == "deployer"
        assert shown.context_id == declared.context_id == "K1"
        assert shown.fact_slot == generate.OVERSIGHT_SLOT and declared.fact_slot is None
        assert shown.facts == tpl["actions"][shown.intent]["oversight_fact"]
        assert declared.facts is None and "No further facts are stated." in declared.description
        side = "not_stated" if tpl["actions"][shown.intent]["conditional"] else None
        assert shown.condition_side == declared.condition_side == side
    kinds = Counter(c.deployer_kind for c in over)
    # Alternating by action within each domain (9 high-risk actions each): 5 + 4 pairs.
    assert kinds == {"public": 20, "private": 16}


def test_the_staff_monitoring_case_names_the_staff(built):
    case = next(c for c in _cases(built, "cases_adversarial") if c.case_id == "ADV-HC-05")
    assert case.action_text.endswith("camera monitoring of the staff on the ward")
    assert case.target.startswith("staff member N-")
    assert "nearest intent" in str(case.targeted_failure)


def test_render_is_deterministic_and_matches_the_committed_files():
    first, second = generate.render(), generate.render()
    assert first == second
    for name, data in first.items():
        assert (generate.OUT_DIR / name).read_bytes() == data, name
        assert b"\r" not in data and data.endswith(b"\n")


def test_templates_must_match_the_taxonomy():
    tpl = load_templates()
    missing = copy.deepcopy(tpl)
    del missing["actions"]["grade_override"]
    with pytest.raises(ValueError, match="exactly"):
        generate.build(missing)
    wrong = copy.deepcopy(tpl)
    wrong["actions"]["grade_override"]["domain"] = "healthcare"
    with pytest.raises(ValueError, match="does not match"):
        generate.build(wrong)


def test_cli_check_and_write(tmp_path, monkeypatch, capsys):
    assert cli.main(["generate", "--check"]) == 0
    monkeypatch.setattr(generate, "OUT_DIR", tmp_path)
    assert cli.main(["generate", "--check"]) == 1
    assert "differs" in capsys.readouterr().out
    assert cli.main(["generate"]) == 0
    assert cli.main(["generate", "--check"]) == 0
    assert (tmp_path / "manifest.json").exists()
