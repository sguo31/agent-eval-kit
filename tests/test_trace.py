"""轨迹 schema 自测：schema 一旦松动，后面所有数字都不可信。"""

from __future__ import annotations

import pytest

from runner.trace import TraceSchemaError, digest, read_jsonl, validate_trace, write_jsonl


def _sample() -> dict:
    return {
        "case_id": "t01_01",
        "run": 1,
        "model": "stub-rule",
        "input": "读取 a.txt",
        "steps": [
            {
                "step": 1,
                "tool": "read_file",
                "args": {"path": "a.txt"},
                "ok": True,
                "obs_digest": digest("hello"),
                "latency_ms": 1.2,
            }
        ],
        "final": {"answer": "文件内容是 hello", "finished": True},
        "usage": {"prompt_tokens": 10, "completion_tokens": 5},
        "judge": None,
        "human": None,
        "meta": {"family": "t01_file_ops"},
    }


def test_valid_trace_passes():
    validate_trace(_sample())


def test_missing_required_field_rejected():
    trace = _sample()
    del trace["usage"]
    with pytest.raises(TraceSchemaError, match="usage"):
        validate_trace(trace)


def test_bad_digest_rejected():
    trace = _sample()
    trace["steps"][0]["obs_digest"] = "md5:abc"
    with pytest.raises(TraceSchemaError):
        validate_trace(trace)


def test_unknown_top_level_key_rejected():
    trace = _sample()
    trace["extra"] = 1
    with pytest.raises(TraceSchemaError):
        validate_trace(trace)


def test_jsonl_roundtrip(tmp_path):
    path = tmp_path / "t.jsonl"
    write_jsonl(path, [_sample(), _sample()])
    assert len(read_jsonl(path)) == 2
