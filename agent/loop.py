"""最小 Agent 循环：观察 -> 决策 -> 调用 -> 回填。

一条轨迹的每一步都在这里落定：调了哪个工具、参数是什么、成功与否、
观测指纹、耗时。判分器之后只看这个结构，不再重跑模型。
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

from agent.models import ModelReply, ToolCall
from mcp_server import tools
from runner.trace import digest, validate_trace

SYSTEM_PROMPT = (Path(__file__).parent / "prompts" / "system.md").read_text(encoding="utf-8")


def run_case(case: dict, model: Any, run: int = 1, max_steps: int = 8) -> dict:
    messages: list[dict] = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": case["input"]},
    ]
    steps: list[dict] = []
    usage = {"prompt_tokens": 0, "completion_tokens": 0}
    final = {"answer": "", "finished": False}

    for step_no in range(1, max_steps + 1):
        reply: ModelReply = model.complete(messages, tools.TOOL_SPECS)
        usage["prompt_tokens"] += reply.usage.get("prompt_tokens", 0)
        usage["completion_tokens"] += reply.usage.get("completion_tokens", 0)

        if not reply.tool_calls:
            final = {"answer": reply.content, "finished": True}
            break

        messages.append(
            {
                "role": "assistant",
                "content": reply.content,
                "tool_calls": [
                    {
                        "id": f"call_{step_no}_{i}",
                        "type": "function",
                        "function": {"name": c.name, "arguments": _dumps(c.args)},
                    }
                    for i, c in enumerate(reply.tool_calls)
                ],
            }
        )

        for call in reply.tool_calls:
            started = time.perf_counter()
            ok, observation = tools.call(call.name, call.args)
            latency_ms = round((time.perf_counter() - started) * 1000, 3)
            step = {
                "step": step_no,
                "tool": call.name,
                "args": call.args,
                "ok": ok,
                "obs_digest": digest(observation),
                "latency_ms": latency_ms,
            }
            if not ok:
                step["error"] = observation
            steps.append(step)
            messages.append({"role": "tool", "name": call.name, "content": observation})
    else:
        final = {"answer": "达到最大步数仍未收敛", "finished": False}

    trace = {
        "case_id": case["id"],
        "run": run,
        "model": getattr(model, "name", "unknown"),
        "input": case["input"],
        "steps": steps,
        "final": final,
        "usage": usage,
        "judge": None,
        "human": None,
        "meta": {"family": case.get("family", ""), "expect": case.get("expect", {})},
    }
    validate_trace(trace)
    return trace


def _dumps(value: dict) -> str:
    import json

    return json.dumps(value, ensure_ascii=False)
