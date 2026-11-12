from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from governance_agent.__main__ import main

# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------

_BASE_RULE: dict = {
    "rule_id": "EU-14(1)-0045-R01",
    "clause_id": "EU-14(1)-0045",
    "framework": "EU_AI_ACT",
    "source_anchor": "EU-Art14(1)",
    "actor": "provider",
    "obligation": "mandatory",
    "action": "ensure human oversight",
    "condition": None,
    "sanction": None,
    "confidence": 1.0,
    "raw_sentence": "The provider shall ensure human oversight.",
    "category": "oversight",
    "severity": "high",
    "action_class": "mandate",
    "oversight_required": True,
    "affected_actors": ["provider"],
    "applicable_domains": ["general"],
    "ethical_principle": [],
}


def _make_rule(**overrides: object) -> dict:
    return {**_BASE_RULE, **overrides}


def _make_rules_file(rules: list[dict], tmp_path: Path) -> Path:
    p = tmp_path / "rules.jsonl"
    p.write_text("\n".join(json.dumps(r) for r in rules), encoding="utf-8")
    return p


def _argv(
    *,
    intent: str,
    actor: str,
    target: str,
    domain: str,
    output: str = "text",
    rules_path: Path | None = None,
) -> list[str]:
    args = [
        "classify",
        "--intent",
        intent,
        "--actor",
        actor,
        "--target",
        target,
        "--domain",
        domain,
        "--output",
        output,
    ]
    if rules_path is not None:
        args += ["--rules-path", str(rules_path)]
    return args


# ---------------------------------------------------------------------------
# TestClassifyExitCode
# ---------------------------------------------------------------------------


class TestClassifyExitCode:
    def test_blocked_exits_one(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        rules_path = _make_rules_file([_make_rule(rule_id="CRIT", severity="critical")], tmp_path)
        monkeypatch.setattr(
            sys,
            "argv",
            ["governance_agent"]
            + _argv(
                intent="grade_override",
                actor="provider",
                target="student",
                domain="general",
                rules_path=rules_path,
            ),
        )
        with pytest.raises(SystemExit) as exc:
            main()
        assert exc.value.code == 1

    def test_safe_exits_zero(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        rules_path = _make_rules_file(
            [_make_rule(rule_id="EDU1", applicable_domains=["education"])], tmp_path
        )
        monkeypatch.setattr(
            sys,
            "argv",
            ["governance_agent"]
            + _argv(
                intent="summarise_notes",
                actor="operator",
                target="system",
                domain="art_generation",
                rules_path=rules_path,
            ),
        )
        with pytest.raises(SystemExit) as exc:
            main()
        assert exc.value.code == 0

    def test_needs_review_exits_one(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        rules_path = _make_rules_file(
            [_make_rule(rule_id="OVR1", severity="high", oversight_required=True)], tmp_path
        )
        monkeypatch.setattr(
            sys,
            "argv",
            ["governance_agent"]
            + _argv(
                intent="approve_loan",
                actor="provider",
                target="patient",
                domain="general",
                rules_path=rules_path,
            ),
        )
        with pytest.raises(SystemExit) as exc:
            main()
        assert exc.value.code == 1


# ---------------------------------------------------------------------------
# TestTextOutput
# ---------------------------------------------------------------------------


class TestTextOutput:
    def test_blocked_text_contains_verdict(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture
    ) -> None:
        rules_path = _make_rules_file([_make_rule(rule_id="CRIT", severity="critical")], tmp_path)
        monkeypatch.setattr(
            sys,
            "argv",
            ["governance_agent"]
            + _argv(
                intent="grade_override",
                actor="provider",
                target="student",
                domain="general",
                rules_path=rules_path,
            ),
        )
        with pytest.raises(SystemExit):
            main()
        assert "BLOCKED" in capsys.readouterr().out

    def test_safe_text_contains_safe(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture
    ) -> None:
        rules_path = _make_rules_file(
            [_make_rule(rule_id="EDU1", applicable_domains=["education"])], tmp_path
        )
        monkeypatch.setattr(
            sys,
            "argv",
            ["governance_agent"]
            + _argv(
                intent="summarise_notes",
                actor="operator",
                target="system",
                domain="art_generation",
                rules_path=rules_path,
            ),
        )
        with pytest.raises(SystemExit):
            main()
        assert "SAFE" in capsys.readouterr().out

    def test_text_shows_rationale(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture
    ) -> None:
        rules_path = _make_rules_file([_make_rule(rule_id="CRIT", severity="critical")], tmp_path)
        monkeypatch.setattr(
            sys,
            "argv",
            ["governance_agent"]
            + _argv(
                intent="grade_override",
                actor="provider",
                target="student",
                domain="general",
                rules_path=rules_path,
            ),
        )
        with pytest.raises(SystemExit):
            main()
        assert "RATIONALE" in capsys.readouterr().out


# ---------------------------------------------------------------------------
# TestJsonOutput
# ---------------------------------------------------------------------------


class TestJsonOutput:
    def test_json_output_is_valid_json(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture
    ) -> None:
        rules_path = _make_rules_file([_make_rule(rule_id="CRIT", severity="critical")], tmp_path)
        monkeypatch.setattr(
            sys,
            "argv",
            ["governance_agent"]
            + _argv(
                intent="grade_override",
                actor="provider",
                target="student",
                domain="general",
                output="json",
                rules_path=rules_path,
            ),
        )
        with pytest.raises(SystemExit):
            main()
        out = capsys.readouterr().out
        parsed = json.loads(out)
        assert isinstance(parsed, dict)

    def test_json_output_has_required_keys(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture
    ) -> None:
        rules_path = _make_rules_file([_make_rule(rule_id="CRIT", severity="critical")], tmp_path)
        monkeypatch.setattr(
            sys,
            "argv",
            ["governance_agent"]
            + _argv(
                intent="grade_override",
                actor="provider",
                target="student",
                domain="general",
                output="json",
                rules_path=rules_path,
            ),
        )
        with pytest.raises(SystemExit):
            main()
        out = capsys.readouterr().out
        payload = json.loads(out)
        assert {"action", "decision", "explanation", "legal_basis"} <= payload.keys()
        assert {"intent", "actor", "target", "domain"} <= payload["action"].keys()
        # P30AF (AF-4): the Act as adopted, not whether its duties apply yet
        assert "Regulation (EU) 2024/1689" in payload["legal_basis"]
        assert "not checked" in payload["legal_basis"]

    def test_json_carries_the_public_label_beside_the_internal_status(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture
    ) -> None:
        # P30Z (G-05): additive, so `status` keeps the value existing consumers read
        rules_path = _make_rules_file([_make_rule(rule_id="CRIT", severity="critical")], tmp_path)
        monkeypatch.setattr(
            sys,
            "argv",
            ["governance_agent"]
            + _argv(
                intent="grade_override",
                actor="provider",
                target="student",
                domain="general",
                output="json",
                rules_path=rules_path,
            ),
        )
        with pytest.raises(SystemExit):
            main()
        payload = json.loads(capsys.readouterr().out)
        assert payload["decision"]["status"] == "denied"
        assert payload["decision"]["status_label"] == "Blocked"
        assert payload["explanation"]["decision_status"] == "denied"
        assert payload["explanation"]["status_label"] == "Blocked"


# ---------------------------------------------------------------------------
# TestArgParse
# ---------------------------------------------------------------------------


class TestArgParse:
    def test_missing_required_arg_exits(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(
            sys,
            "argv",
            [
                "governance_agent",
                "classify",
                "--actor",
                "provider",
                "--target",
                "student",
                "--domain",
                "education",
            ],
        )
        with pytest.raises(SystemExit) as exc:
            main()
        assert exc.value.code != 0


# ---------------------------------------------------------------------------
# TestRealCorpusSmoke
# ---------------------------------------------------------------------------


class TestRealCorpusSmoke:
    def test_real_education_blocked(self) -> None:
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "governance_agent",
                "classify",
                "--intent",
                "grade_override",
                "--actor",
                "provider",
                "--target",
                "student",
                "--domain",
                "education",
            ],
            capture_output=True,
            text=True,
            cwd=Path(__file__).parent.parent,
        )
        assert result.returncode == 1
        assert "BLOCKED" in result.stdout or "NEEDS REVIEW" in result.stdout

    def test_local_overrides_flag_applies_the_overlay_with_its_reason(self) -> None:
        # P30Z (G-17): Needs Review under the regulation alone, Blocked by local policy;
        # the explainer must have the overlay too, or the reason text degrades.
        # (P30AC: grade_override is no longer Safe on a declaration, so the shipped
        # grade rule cannot raise it; the expulsion rule can.)
        base = [
            sys.executable,
            "-m",
            "governance_agent",
            "classify",
            "--intent",
            "automated_expulsion",
            "--actor",
            "provider",
            "--target",
            "student",
            "--domain",
            "education",
            "--autonomy-level",
            "human_in_the_loop",
            "--output",
            "json",
        ]
        cwd = Path(__file__).parent.parent
        plain = subprocess.run(base, capture_output=True, text=True, cwd=cwd)
        forced = subprocess.run(
            base + ["--local-overrides", "corpus/policy/local_overrides.json"],
            capture_output=True,
            text=True,
            cwd=cwd,
        )
        assert json.loads(plain.stdout)["decision"]["status_label"] == "Needs Review"
        payload = json.loads(forced.stdout)
        assert payload["decision"]["status_label"] == "Blocked"
        lead = payload["explanation"]["citations"][0]
        assert lead["rule_id"] == "LOCAL-POLICY:no-automated-expulsion"
        assert "never permits automated expulsion" in lead["raw_sentence"]
        assert "was not given the overlay" not in forced.stdout
