from __future__ import annotations

import json
import logging
from datetime import datetime

from src.logger import _JsonFormatter, get_logger


def _make_record(message: str = "test message", **extra: object) -> logging.LogRecord:
    record = logging.LogRecord(
        name="test.logger",
        level=logging.INFO,
        pathname="",
        lineno=0,
        msg=message,
        args=(),
        exc_info=None,
    )
    for key, val in extra.items():
        setattr(record, key, val)
    return record


class TestJsonFormatter:
    def test_format_returns_valid_json(self) -> None:
        fmt = _JsonFormatter()
        output = fmt.format(_make_record())
        assert json.loads(output)

    def test_required_fields_present(self) -> None:
        fmt = _JsonFormatter()
        data = json.loads(fmt.format(_make_record("hello world")))
        assert data["message"] == "hello world"
        assert "timestamp" in data
        assert "level" in data
        assert "logger" in data

    def test_level_is_info_string(self) -> None:
        fmt = _JsonFormatter()
        data = json.loads(fmt.format(_make_record()))
        assert data["level"] == "INFO"

    def test_extra_fields_included(self) -> None:
        fmt = _JsonFormatter()
        record = _make_record("msg", intent="deploy_model", domain="healthcare")
        data = json.loads(fmt.format(record))
        assert data["intent"] == "deploy_model"
        assert data["domain"] == "healthcare"

    def test_timestamp_is_iso8601(self) -> None:
        fmt = _JsonFormatter()
        data = json.loads(fmt.format(_make_record()))
        datetime.fromisoformat(data["timestamp"])


class TestGetLogger:
    def test_returns_logger_instance(self) -> None:
        assert isinstance(get_logger("test.p29.a"), logging.Logger)

    def test_same_name_returns_same_logger(self) -> None:
        assert get_logger("test.p29.b") is get_logger("test.p29.b")

    def test_logger_has_stream_handler(self) -> None:
        logger = get_logger("test.p29.c")
        assert any(isinstance(h, logging.StreamHandler) for h in logger.handlers)

    def test_handler_uses_json_formatter(self) -> None:
        logger = get_logger("test.p29.d")
        stream_handlers = [h for h in logger.handlers if isinstance(h, logging.StreamHandler)]
        assert any(isinstance(h.formatter, _JsonFormatter) for h in stream_handlers)

    def test_no_propagation(self) -> None:
        logger = get_logger("test.p29.e")
        assert logger.propagate is False

    def test_multiple_calls_no_duplicate_handlers(self) -> None:
        name = "test.p29.f"
        get_logger(name)
        get_logger(name)
        logger = logging.getLogger(name)
        stream_handlers = [h for h in logger.handlers if isinstance(h, logging.StreamHandler)]
        assert len(stream_handlers) == 1
