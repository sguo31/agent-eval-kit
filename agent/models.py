"""模型客户端：本地 stub 与云端 OpenAI 兼容接口，同一套接口。

为什么要有 stub：网络和 Key 是外部依赖，基建阶段不该被它卡住。
但 stub 只用来验证「链路通不通」，它产生的轨迹不能当作评测结论——
真正跑基线必须用 CloudModel，这一点写进 README，避免自欺。
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field

import requests


@dataclass
class ToolCall:
    name: str
    args: dict = field(default_factory=dict)


@dataclass
class ModelReply:
    content: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)
    usage: dict = field(default_factory=lambda: {"prompt_tokens": 0, "completion_tokens": 0})


class StubModel:
    """按关键词做固定决策的假模型，零成本、确定性，只用于链路自检。"""

    name = "stub-rule"

    def complete(self, messages: list[dict], tool_specs: list[dict]) -> ModelReply:
        last_user = next(
            (m["content"] for m in messages if m["role"] == "user"), ""
        )
        tool_obs = [m for m in messages if m["role"] == "tool"]

        if tool_obs:
            return ModelReply(
                content=f"已完成，最后一步观测：{tool_obs[-1]['content'][:120]}",
                usage={"prompt_tokens": 0, "completion_tokens": 0},
            )

        if "不用调用" in last_user or "直接回答" in last_user:
            return ModelReply(content="这一步不需要工具，直接作答。")

        path = re.search(r"[\w\-./]+\.(?:txt|md|json|yaml)", last_user)
        target = path.group(0) if path else "a.txt"

        if any(word in last_user for word in ("新建", "写入", "内容是", "改成")):
            content = "hello eval"
            quoted = re.search(r"内容是[“\"](.+?)[”\"]", last_user)
            if quoted:
                content = quoted.group(1)
            return ModelReply(
                tool_calls=[ToolCall("write_file", {"path": target, "content": content})],
                usage={"prompt_tokens": 0, "completion_tokens": 0},
            )

        return ModelReply(
            tool_calls=[ToolCall("read_file", {"path": target})],
            usage={"prompt_tokens": 0, "completion_tokens": 0},
        )


class CloudModel:
    """OpenAI 兼容接口（DeepSeek / 通义 / 智谱任一）。"""

    def __init__(
        self,
        model: str | None = None,
        base_url: str | None = None,
        api_key: str | None = None,
        temperature: float = 0.0,
        timeout: int = 60,
    ) -> None:
        self.model = model or os.environ.get("AGENT_MODEL", "deepseek-chat")
        self.base_url = (base_url or os.environ.get("OPENAI_BASE_URL", "")).rstrip("/")
        self.api_key = api_key or os.environ.get("OPENAI_API_KEY", "")
        self.temperature = temperature
        self.timeout = timeout
        if not self.base_url or not self.api_key:
            raise RuntimeError(
                "缺少 OPENAI_BASE_URL 或 OPENAI_API_KEY，先复制 .env.example 为 .env"
            )
        self.name = self.model

    def complete(self, messages: list[dict], tool_specs: list[dict]) -> ModelReply:
        payload = {
            "model": self.model,
            "messages": messages,
            "tools": tool_specs,
            "temperature": self.temperature,
        }
        resp = requests.post(
            f"{self.base_url}/chat/completions",
            headers={"Authorization": f"Bearer {self.api_key}"},
            json=payload,
            timeout=self.timeout,
        )
        resp.raise_for_status()
        data = resp.json()
        choice = data["choices"][0]["message"]
        usage = data.get("usage", {})
        calls = []
        for raw in choice.get("tool_calls") or []:
            fn = raw.get("function", {})
            try:
                args = json.loads(fn.get("arguments") or "{}")
            except json.JSONDecodeError:
                args = {"__raw__": fn.get("arguments")}  # 坏 JSON 也要落盘，属于被测行为
            calls.append(ToolCall(fn.get("name", ""), args))
        return ModelReply(
            content=choice.get("content") or "",
            tool_calls=calls,
            usage={
                "prompt_tokens": usage.get("prompt_tokens", 0),
                "completion_tokens": usage.get("completion_tokens", 0),
            },
        )


def build_model(kind: str) -> StubModel | CloudModel:
    return StubModel() if kind == "stub" else CloudModel()


def load_dotenv(path: str = ".env") -> None:
    """极简 .env 读取，避免为一个功能引入额外依赖。"""
    from pathlib import Path

    env_path = Path(path)
    if not env_path.is_file():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip())
