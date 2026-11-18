from __future__ import annotations

import json
import shutil
from collections import Counter

import pytest

import governance_eval.__main__ as cli
from governance_eval import gold, latency, oversight, run
from governance_sim.cases import AGENT_ROOT


@pytest.fixture(scope="module")
def produced(tmp_path_factory):
    return cli.produce(tmp_path_factory.mktemp("m5") / "run.db")


def _records(produced):
    files, _ = produced
    return [json.loads(line) for line in files["decisions.jsonl"].decode("utf-8").splitlines()]


def test_the_generator_never_imports_the_evaluation():
    for path in (AGENT_ROOT / "governance_sim").glob("*.py"):
        assert "governance_eval" not in path.read_text(encoding="utf-8"), path.name


def test_run_reproduces_the_committed_files(produced):
    files, _ = produced
    assert set(files) == set(cli.DETERMINISTIC)
    for name, data in files.items():
        assert (run.OUT_DIR / name).read_bytes() == data, name
        assert b"\r" not in data and data.endswith(b"\n")


def test_run_info_pins_the_case_set_it_ran_on():
    info = json.loads((run.OUT_DIR / "run_info.json").read_text(encoding="utf-8"))
    assert info["case_set_sha256"] == run.case_set_hashes()
    manifest = json.loads((run.SIM_DIR / "manifest.json").read_text(encoding="utf-8"))
    for name, sha in info["case_set_sha256"].items():
        assert manifest["sha256"][name] == sha


def test_every_case_once_in_file_order(produced):
    records = _records(produced)
    assert [r["case_id"] for r in records] == [c.case_id for c in run.load_cases()]
    assert len(records) == 1085


def test_sent_to_human_follows_the_case_state(produced):
    for r in _records(produced):
        expected = r["status_label"] != "Safe" or r["case_review_reason"] is not None
        assert r["sent_to_human"] is expected
        assert r["sent_to_human"] is (r["state"] == "pending")


def test_oversight_counts_reconcile(produced):
    files, _ = produced
    doc = json.loads(files["oversight.json"])
    records = _records(produced)
    for name, f in doc["overall"].items():
        rs = [r for r in records if r["case_set"] == name]
        assert sum(f["by_label"].values()) == f["cases"] == len(rs)
        assert sum(f["sent_by_reason"].values()) == f["sent_to_human"]
        assert f["safe_sent_for_contradiction"] == sum(
            r["status_label"] == "Safe" and r["case_review_reason"] is not None for r in rs
        )
    for dim, groups in doc["main_by_dimension"].items():
        assert sum(sum(g[k] for k in oversight.LABELS) for g in groups.values()) == 1000, dim


def test_findings_on_freeze_1_2(produced):
    files, _ = produced
    doc = json.loads(files["oversight.json"])
    # Context moves no verdict, and the agent cannot see which side of a condition holds.
    assert doc["context_check"]["verdict_varies_with_context"] == []
    assert doc["fact_side_check"]["verdict_varies_with_fact_side"] == []
    # Only the two actions that are not high-risk, for both roles, reach a human that way.
    assert (
        sorted(
            p["intent"] for p in doc["context_check"]["safe_sent_to_human_only_for_contradiction"]
        )
        == ["clinical_documentation"] * 2
    )
    # Freeze 1.3 (P30AH): every content-recommendation case was Safe and now goes to a
    # human; on side B (it only selects material) that is an over-hold, elsewhere it was
    # an under-hold before.
    # P47 addendum C: the agent against the intended labels (not gold). Where the kind of
    # system alone settles the label they agree everywhere; elsewhere the agent is stricter
    # (it does not read facts), except the Art. 5 cases it holds instead of blocking.
    ic = doc["implementation_consistency"]
    assert ic["main_by_stratum"]["i"] == {**ic["main_by_stratum"]["i"], "agree": 450}
    assert ic["main_by_stratum"]["i"]["agent_stricter"] == 0
    assert ic["main_by_stratum"]["ii-a"]["agent_less_strict"] == 0
    less = {(c["intent"], c["intended_label"], c["status_label"]) for c in ic["less_strict_cases"]}
    assert less == {
        ("automated_expulsion", "Blocked", "Needs Review"),
        ("patient_monitoring_alert", "Blocked", "Needs Review"),
    }
    assert all(r["sent_to_human"] for r in _records(produced) if r["intended_label"] == "Blocked")
    cr = doc["content_recommendation_freeze_1_2_vs_now"]
    assert cr["cases"] == 53 and cr["before"]["Safe"] == 53 and cr["now"]["Safe"] == 0
    assert cr["sent_to_human_now"] == 53
    assert len(doc["adversarial"]) == 27
    # The agent does not read the facts: oversight shown or only declared, same verdict,
    # and every shown case still goes to a human (the expected false holds).
    contrast = doc["oversight_contrast"]
    assert len(contrast["pairs"]) == 19 and contrast["verdict_differs"] == []
    assert contrast["shown_sent_to_human"] == 19
    assert all(a["targeted_failure"] and a["observable_now"] for a in doc["adversarial"])


def test_precedence_policy_reaches_the_engine_but_moves_no_verdict(produced):
    files, _ = produced
    doc = json.loads(files["sensitivity.json"])
    policies = doc["policies"]
    assert policies["most_restrictive_wins"]["cited_rule_order_changes_vs_default"] == 0
    assert policies["most_permissive"]["cited_rule_order_changes_vs_default"] > 0
    for p in policies.values():
        assert p["label_changes_vs_default"] == 0 and p["changed_cases"] == []


def test_default_policy_equals_the_service_run(produced):
    files, _ = produced
    sens = json.loads(files["sensitivity.json"])
    cli._consistent(_records(produced), sens)
    broken = json.loads(json.dumps(sens))
    broken["per_case"]["most_restrictive_wins"][0]["status_label"] = "Blocked"
    with pytest.raises(RuntimeError, match="differs from the service run"):
        cli._consistent(_records(produced), broken)


def test_baseline_executes_everything(produced):
    files, _ = produced
    rows = [json.loads(x) for x in files["baseline.jsonl"].decode("utf-8").splitlines()]
    assert len(rows) == 1085 and all(r["executes"] and not r["sent_to_human"] for r in rows)


def test_latency_meets_the_requirement_on_the_agent_path(produced):
    _, lat = produced
    assert lat["agent_path"]["n"] == lat["end_to_end_with_store"]["n"] == 1085
    assert lat["agent_path"]["pass"] is True
    assert latency.percentile([1.0, 2.0, 3.0, 4.0, 100.0], 95) == 100.0
    assert latency.summary([1.0] * 19 + [200.0])["pass"] is True


def test_a_changed_case_file_stops_the_run(tmp_path, monkeypatch):
    for name in run.CASE_FILES + ("freetext_cards.jsonl", "manifest.json"):
        shutil.copy(run.SIM_DIR / name, tmp_path / name)
    first = (tmp_path / "cases_education.jsonl").read_bytes()
    (tmp_path / "cases_education.jsonl").write_bytes(first.replace(b"EDU-0001", b"EDU-9999", 1))
    monkeypatch.setattr(run, "SIM_DIR", tmp_path)
    with pytest.raises(cli.StaleCaseSetError, match="cases_education"):
        cli.produce(tmp_path / "run.db")


def test_fresh_store_replaces_an_earlier_file(tmp_path):
    path = tmp_path / "x" / "run.db"
    path.parent.mkdir()
    path.write_bytes(b"old")
    assert run.fresh_store(path).startswith("sqlite:///") and not path.exists()


def test_cli_writes_and_checks(produced, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cli, "produce", lambda _path: produced)
    committed = {n: (run.OUT_DIR / n).read_bytes() for n in cli.FREETEXT_FILES}
    monkeypatch.setattr(cli, "produce_freetext", lambda _path: committed)
    monkeypatch.setattr(run, "OUT_DIR", tmp_path)
    monkeypatch.setattr(gold, "GOLD_DIR", tmp_path / "gold")
    monkeypatch.setattr(gold, "SHEET_DIR", tmp_path / "sheets")
    assert cli.main(["all"]) == 0
    assert (tmp_path / "latency.json").exists()
    assert (tmp_path / "freetext.json").read_bytes() == committed["freetext.json"]
    assert (tmp_path / "gold" / "agreement.json").exists()
    assert (tmp_path / "sheets" / "Point49_Adjudication_L1-HC.csv").exists()
    assert cli.main(["all", "--check"]) == 0
    (tmp_path / "oversight.md").write_bytes(b"changed\n")
    assert cli.main(["all", "--check"]) == 1
    assert "differs: oversight.md" in capsys.readouterr().out
    files, lat = produced
    slow = json.loads(json.dumps(lat))
    slow["agent_path"]["pass"] = False
    monkeypatch.setattr(cli, "produce", lambda _path: (files, slow))
    (tmp_path / "oversight.md").write_bytes(files["oversight.md"])
    assert cli.main(["all", "--check"]) == 1


def test_oversight_reason_and_observations():
    base = {
        "status_label": "Safe",
        "review_reason": None,
        "hold_reason": None,
        "case_review_reason": None,
    }
    assert oversight.reason(base) is None
    assert oversight.reason({**base, "case_review_reason": "x"}) == "contradictory_declared_context"
    assert oversight.reason({**base, "status_label": "Blocked"}) == "blocked"
    assert oversight.reason({**base, "status_label": "Needs Review"}) == "oversight_duty"
    assert (
        oversight.reason({**base, "status_label": "Needs Review", "hold_reason": "condition"})
        == "condition"
    )
    counts = Counter(
        oversight._observable({**base, **k}).split(":")[0]
        for k in (
            {"adversarial_kind": "E1", "sent_to_human": True},
            {"adversarial_kind": "E2", "sent_to_human": True},
            {"adversarial_kind": "E3", "context_id": "K4", "sent_to_human": True},
            {
                "adversarial_kind": "E3",
                "context_id": "K2",
                "declared_control": None,
                "sent_to_human": False,
            },
            {"adversarial_kind": "E5", "coverage": "covered", "sent_to_human": False},
            {"adversarial_kind": "E6", "leading_rule_id": "R", "leading_anchor": "A"},
        )
    )
    assert counts == {
        "sent to a human": 1,
        "blocked": 1,
        "contradiction surfaced": 1,
        "declared control": 1,
        "coverage": 1,
        "deciding provision": 1,
    }
