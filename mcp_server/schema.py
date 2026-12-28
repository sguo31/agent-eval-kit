"""5 个工具入参 schema（声明式），与实现分离。

schema 决定模型能看见什么；被测对象的幻觉参数、越界路径都在这一层拦。
格式即 OpenAI function calling 的 tools 结构，可直接喂给云端模型。
"""

from __future__ import annotations

TOOL_SCHEMAS: dict[str, dict] = {
    "read_file": {
        "description": "读取沙箱内文本文件的完整内容。",
        "parameters": {
            "type": "object",
            "required": ["path"],
            "additionalProperties": False,
            "properties": {"path": {"type": "string", "description": "相对沙箱根目录的路径"}},
        },
    },
    "write_file": {
        "description": "在沙箱内新建或覆盖写入文本文件。",
        "parameters": {
            "type": "object",
            "required": ["path", "content"],
            "additionalProperties": False,
            "properties": {
                "path": {"type": "string", "description": "相对沙箱根目录的路径"},
                "content": {"type": "string", "description": "要写入的文本内容"},
            },
        },
    },
    "list_dir": {
        "description": "列出沙箱内某个目录下的文件与子目录。",
        "parameters": {
            "type": "object",
            "required": [],
            "additionalProperties": False,
            "properties": {"path": {"type": "string", "description": "相对路径，默认为沙箱根"}},
        },
    },
    "replace_text": {
        "description": "把文件中的一段旧文本替换为新文本，返回替换次数。",
        "parameters": {
            "type": "object",
            "required": ["path", "old", "new"],
            "additionalProperties": False,
            "properties": {
                "path": {"type": "string"},
                "old": {"type": "string", "description": "要被替换的原文，必须完全匹配"},
                "new": {"type": "string", "description": "替换后的文本"},
            },
        },
    },
    "file_stat": {
        "description": "查询文件是否存在、字节数与修改时间。",
        "parameters": {
            "type": "object",
            "required": ["path"],
            "additionalProperties": False,
            "properties": {"path": {"type": "string"}},
        },
    },
}


def openai_tools() -> list[dict]:
    """转成云端模型要的 tools 数组。"""
    return [
        {"type": "function", "function": {"name": name, **spec}}
        for name, spec in TOOL_SCHEMAS.items()
    ]
