"""Tests for the CLI's free-text path and audit log (M3b-P36).

The in-process tests replace the classifier with a stub, so they cost nothing; one
subprocess smoke test runs the real classifier end to end.
"""

from __future__ import annotations

import json
import logging
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

import governance_agent.__main__ as cli
from src.logger import AUDIT_LOGGER, audit_log
from src.models import OUT_OF_COVERAGE, Action

_RULE: dict = {
    "rule_id": "EDU-1",
    "clause_id": "EU-14(1)-0045",
    "framework": "EU_AI_ACT",
    "source_anchor": "EU-Art14(1)",
    "actor": "provider",
    "obligation": "recommended",
    "action": "inform the user",
    "condition": None,
    "sanction": None,
    "confidence": 1.0,
    "raw_sentence": "The provider should inform the user.",
    "category": "transparency",
    "severity": "medium",
    "action_class": "mandate",
    "oversight_required": False,
    "affected_actors": ["provider"],
    "applicable_domains": ["education"],
    "ethical_principle": [],
}


class _Stub:
    """Stands in for ActionClassifier: a fixed intent and confidence."""

    def __init__(self, confidence: float) -> None:
        self.confidence = confidence
        self.calls: list[tuple[str, str]] = []

    def to_action(
        self, text: str, domain: str, actor: str, target: str, payload: dict[str, Any]
    ) -> Action:
        if not text.strip():
            raise ValueError("text to classify is empty")
        self.calls.append((text, domain))
        return Action(
            intent="feedback_generation",
            actor=actor,
            target=target,
            domain=domain,
            payload=payload,
            intent_confidence=self.confidence,
            source_text=text,
        )


def _run(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    *args: str,
    confidence: float = 0.9,
    domain: str = "education",
) -> tuple[int, _Stub]:
    rules = tmp_path / "rules.jsonl"
    rules.write_text(json.dumps(_RULE), encoding="utf-8")
    stub = _Stub(confidence)
    monkeypatch.setattr(cli, "_new_classifier", lambda: stub)
    argv = ["classify", "--actor", "provider", "--target", "student", "--domain", domain]
    monkeypatch.setattr(sys, "argv", ["governance_agent", *argv, *args, "--rules-path", str(rules)])
    with pytest.raises(SystemExit) as exc:
        cli.main()
    return int(exc.value.code or 0), stub


def test_text_is_classified_and_decided(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code, stub = _run(monkeypatch, tmp_path, "--text", "write feedback on the essay")
    out = capsys.readouterr().out
    assert code == 0 and stub.calls == [("write feedback on the essay", "education")]
    assert "Text    : write feedback on the essay" in out
    assert "Intent  : feedback_generation  (classified, confidence 0.90, threshold 0.60)" in out
    assert "SAFE" in out


def test_low_confidence_text_output_is_ascii_safe(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code, _ = _run(monkeypatch, tmp_path, "--text", "something vague", confidence=0.41)
    out = capsys.readouterr().out
    assert code == 1 and "NEEDS REVIEW" in out and "0.41" in out
    out.encode("cp1252")  # a redirected Windows console; "τ" would not encode


def test_json_output_carries_the_classification(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _run(monkeypatch, tmp_path, "--text", "book a table", "--output", "json", domain="other")
    doc = json.loads(capsys.readouterr().out)
    assert doc["action"]["source_text"] == "book a table"
    assert doc["action"]["intent_confidence"] == 0.9
    assert doc["classification"] == {
        "intent": "feedback_generation",
        "confidence": 0.9,
        "threshold": 0.6,
        "below_threshold": False,
        "domain_covered": False,
    }
    assert doc["decision"]["review_reason"] == OUT_OF_COVERAGE


def test_structured_json_has_no_classification(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _, stub = _run(monkeypatch, tmp_path, "--intent", "feedback_generation", "--output", "json")
    doc = json.loads(capsys.readouterr().out)
    assert doc["classification"] is None and doc["action"]["source_text"] is None
    assert stub.calls == []


def test_threshold_off_is_shown(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # M3a-P30Z: the CLI builds its pipeline config from this name too, so the stand-in
    # is a real AgentConfig with the threshold off (display and engine agree).
    real = cli.AgentConfig

    def _off(**kwargs: object) -> object:
        return real(**{**kwargs, "confidence_threshold": None})

    monkeypatch.setattr(cli, "AgentConfig", _off)
    _run(monkeypatch, tmp_path, "--text", "write feedback")
    assert "threshold off" in capsys.readouterr().out


def test_empty_text_is_an_error(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code, _ = _run(monkeypatch, tmp_path, "--text", "   ")
    assert code == 2
    assert "empty" in capsys.readouterr().err


@pytest.mark.parametrize(
    "args", [(), ("--intent", "feedback_generation", "--text", "write feedback")]
)
def test_exactly_one_of_intent_and_text(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, args: tuple[str, ...]
) -> None:
    code, _ = _run(monkeypatch, tmp_path, *args)
    assert code == 2


def test_audit_log_writes_one_line_per_decision(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    log = tmp_path / "audit.jsonl"
    _run(monkeypatch, tmp_path, "--text", "write feedback", "--audit-log", str(log), confidence=0.4)
    _run(monkeypatch, tmp_path, "--intent", "feedback_generation", "--audit-log", str(log))
    assert capsys.readouterr().err == ""
    classified, structured = [json.loads(line) for line in log.read_text("utf-8").splitlines()]
    assert classified["message"] == "governance_decision"
    assert classified["source_text"] == "write feedback"
    assert (classified["intent_confidence"], classified["confidence_threshold"]) == (0.4, 0.6)
    assert classified["below_threshold"] is True
    assert classified["review_reason"] == "low_confidence"
    assert structured["source_text"] is None and structured["below_threshold"] is False


def test_no_audit_log_without_the_flag(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    _run(monkeypatch, tmp_path, "--text", "write feedback")
    assert list(tmp_path.glob("*.jsonl")) == [tmp_path / "rules.jsonl"]


def test_audit_log_restores_the_logger(tmp_path: Path) -> None:
    logger = logging.getLogger(AUDIT_LOGGER)
    before = (logger.level, [(h, h.level) for h in logger.handlers])
    with audit_log(tmp_path / "a.jsonl"):
        assert logger.level == logging.INFO
    assert (logger.level, [(h, h.level) for h in logger.handlers]) == before


def test_real_free_text_smoke() -> None:
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "governance_agent",
            "classify",
            "--text",
            "override the final mark on assignment 3",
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
    assert result.returncode == 1, result.stderr
    assert "Intent  : grade_override  (classified, confidence" in result.stdout
    assert "BLOCKED" in result.stdout or "NEEDS REVIEW" in result.stdout
