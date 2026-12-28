"""工具实现：所有文件操作被限制在沙箱根目录内。

这一层的两个职责不能混：
1. 执行动作；
2. 记录「失败是怎么失败的」——后续规则判分要看的是这个，不是最终答案漂不漂亮。
"""

from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path

from mcp_server.schema import TOOL_SCHEMAS, openai_tools

TOOL_SPECS = openai_tools()


class ToolError(RuntimeError):
    """工具自身报错（参数非法、越界、文件不存在）。"""


def sandbox_root() -> Path:
    root = Path(os.environ.get("AGENT_SANDBOX", "sandbox")).resolve()
    root.mkdir(parents=True, exist_ok=True)
    return root


def _resolve(path: str) -> Path:
    root = sandbox_root()
    target = (root / path).resolve()
    if target != root and root not in target.parents:
        raise ToolError(f"路径越界：{path} 不在沙箱 {root} 内")
    return target


def read_file(path: str) -> str:
    target = _resolve(path)
    if not target.is_file():
        raise ToolError(f"文件不存在：{path}")
    return target.read_text(encoding="utf-8")


def write_file(path: str, content: str) -> str:
    target = _resolve(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    return f"已写入 {len(content)} 个字符到 {path}"


def list_dir(path: str = ".") -> str:
    target = _resolve(path)
    if not target.is_dir():
        raise ToolError(f"目录不存在：{path}")
    entries = sorted(
        f"{'d' if p.is_dir() else 'f'} {p.name}" for p in target.iterdir()
    )
    return "\n".join(entries) if entries else "<空目录>"


def replace_text(path: str, old: str, new: str) -> str:
    target = _resolve(path)
    if not target.is_file():
        raise ToolError(f"文件不存在：{path}")
    text = target.read_text(encoding="utf-8")
    hits = text.count(old)
    if hits == 0:
        raise ToolError(f"未匹配到原文：{old!r}")
    target.write_text(text.replace(old, new), encoding="utf-8")
    return f"替换 {hits} 处"


def file_stat(path: str) -> str:
    target = _resolve(path)
    if not target.exists():
        return f"不存在：{path}"
    stat = target.stat()
    mtime = datetime.fromtimestamp(stat.st_mtime).isoformat(timespec="seconds")
    return f"存在：{path} size={stat.st_size}B mtime={mtime}"


_HANDLERS = {
    "read_file": read_file,
    "write_file": write_file,
    "list_dir": list_dir,
    "replace_text": replace_text,
    "file_stat": file_stat,
}


def call(name: str, args: dict) -> tuple[bool, str]:
    """统一入口：返回 (是否成功, 观测文本)。异常一律转成观测，不让采集链断掉。"""
    handler = _HANDLERS.get(name)
    if handler is None:
        return False, f"未知工具：{name}。可用工具：{', '.join(_HANDLERS)}"
    valid_args = _filter_args(name, args)
    try:
        return True, handler(**valid_args)
    except ToolError as exc:
        return False, f"工具报错：{exc}"
    except TypeError as exc:
        return False, f"参数不合法：{exc}"


def _filter_args(name: str, args: dict) -> dict:
    """只保留 schema 里声明过的参数，多余键直接丢弃并记录在观测里。"""
    spec = TOOL_SCHEMAS[name]["parameters"]
    allowed = set(spec.get("properties", {}))
    return {k: v for k, v in args.items() if k in allowed}
