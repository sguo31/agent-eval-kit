"""轨迹 schema 与 JSONL 读写。

schema 是这套工具链的地基：先把它定死，采集、判分、报告才有共同语言。
一条轨迹 = 一次用例运行，记录「输入 -> 每步工具调用 -> 最终答案 -> 成本」。
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable
from pathlib import Path
from typing import Any

import jsonschema

STEP_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["step", "tool", "args", "ok", "obs_digest", "latency_ms"],
    "additionalProperties": False,
    "properties": {
        "step": {"type": "integer", "minimum": 1},
        "tool": {"type": "string", "minLength": 1},
        "args": {"type": "object"},
        "ok": {"type": "boolean"},
        "obs_digest": {"type": "string", "pattern": r"^sha256:[0-9a-f]{64}$"},
        "latency_ms": {"type": "number", "minimum": 0},
        "error": {"type": "string"},
    },
}

TRACE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["case_id", "run", "model", "input", "steps", "final", "usage"],
    "additionalProperties": False,
    "properties": {
        "case_id": {"type": "string", "minLength": 1},
        "run": {"type": "integer", "minimum": 1},
        "model": {"type": "string", "minLength": 1},
        "input": {"type": "string"},
        "steps": {"type": "array", "items": STEP_SCHEMA},
        "final": {
            "type": "object",
            "required": ["answer", "finished"],
            "additionalProperties": False,
            "properties": {
                "answer": {"type": "string"},
                "finished": {"type": "boolean"},
            },
        },
        "usage": {
            "type": "object",
            "required": ["prompt_tokens", "completion_tokens"],
            "additionalProperties": False,
            "properties": {
                "prompt_tokens": {"type": "integer", "minimum": 0},
                "completion_tokens": {"type": "integer", "minimum": 0},
            },
        },
        "judge": {
            "type": ["object", "null"],
            "additionalProperties": False,
            "properties": {
                "score": {"type": ["integer", "null"]},
                "rationale": {"type": "string"},
            },
        },
        "human": {
            "type": ["object", "null"],
            "additionalProperties": False,
            "properties": {
                "score": {"type": ["integer", "null"]},
                "labeler": {"type": "string"},
                "round": {"type": "integer", "minimum": 1},
            },
        },
        "meta": {"type": "object"},
    },
}


class TraceSchemaError(ValueError):
    """轨迹不符合 schema 时抛出，带可读的字段级原因。"""


def digest(text: str) -> str:
    """观测摘要：不把整段工具返回塞进轨迹，只留指纹，便于比对与去重。"""
    return "sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest()


def validate_trace(trace: dict[str, Any]) -> None:
    validator = jsonschema.Draft202012Validator(TRACE_SCHEMA)
    errors = sorted(validator.iter_errors(trace), key=lambda e: list(e.path))
    if errors:
        lines = []
        for err in errors:
            where = ".".join(str(p) for p in err.path) or "<root>"
            lines.append(f"{where}: {err.message}")
        raise TraceSchemaError("轨迹不符合 schema -> " + "; ".join(lines))


def is_valid(trace: dict[str, Any]) -> bool:
    try:
        validate_trace(trace)
    except TraceSchemaError:
        return False
    return True


def write_jsonl(path: str | Path, records: Iterable[dict[str, Any]]) -> int:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with path.open("w", encoding="utf-8") as fh:
        for record in records:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")
            count += 1
    return count


def read_jsonl(path: str | Path) -> list[dict[str, Any]]:
    records = []
    with Path(path).open("r", encoding="utf-8") as fh:
        for line_no, line in enumerate(fh, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError as exc:  # 定位到坏行，别让采集产物静默失效
                raise TraceSchemaError(f"{path} 第 {line_no} 行不是合法 JSON: {exc}") from exc
    return records
