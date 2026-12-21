import json
import logging
from pathlib import Path

from fde_kit.logging import JsonFormatter, configure, log_call, request_id


def test_json_formatter_includes_request_id_and_ctx() -> None:
    token = request_id.set("req-42")
    try:
        record = logging.LogRecord(
            name="fde_kit.llm",
            level=logging.INFO,
            pathname=__file__,
            lineno=1,
            msg="request attempt",
            args=(),
            exc_info=None,
        )
        record.ctx = {"attempt": 1, "status": 200}
        payload = json.loads(JsonFormatter().format(record))
    finally:
        request_id.reset(token)

    assert payload["request_id"] == "req-42"
    assert payload["msg"] == "request attempt"
    assert payload["attempt"] == 1
    assert payload["status"] == 200


def test_configure_attaches_json_formatter() -> None:
    root = logging.getLogger()
    old_handlers, old_level = list(root.handlers), root.level
    try:
        configure(logging.DEBUG)
        assert root.level == logging.DEBUG
        assert len(root.handlers) == 1
        assert isinstance(root.handlers[0].formatter, JsonFormatter)
        assert logging.getLogger("httpx").level == logging.WARNING
    finally:
        root.handlers[:] = old_handlers
        root.setLevel(old_level)


def test_log_call_appends_jsonl(tmp_path: Path) -> None:
    log_file = tmp_path / "nested" / "llm_calls.jsonl"
    log_call({"model": "claude-sonnet-4-6", "cost_usd": 0.01}, log_file)
    log_call({"model": "gpt-4o", "cost_usd": 0.02}, log_file)

    lines = log_file.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2
    assert json.loads(lines[0]) == {"model": "claude-sonnet-4-6", "cost_usd": 0.01}
    assert json.loads(lines[1]) == {"model": "gpt-4o", "cost_usd": 0.02}
