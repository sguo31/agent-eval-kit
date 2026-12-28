"""分层 conftest：会话级管沙箱目录，函数级管单条用例的干净环境。

作用域不是装饰，选错会让你在 fixture 嵌套里迷路。
"""

from __future__ import annotations

import os
import shutil
from pathlib import Path

import pytest


@pytest.fixture(scope="session")
def sandbox(tmp_path_factory) -> Path:
    root = tmp_path_factory.mktemp("sandbox")
    os.environ["AGENT_SANDBOX"] = str(root)
    return root


@pytest.fixture()
def clean_sandbox(sandbox: Path) -> Path:
    for child in sandbox.iterdir():
        shutil.rmtree(child) if child.is_dir() else child.unlink()
    return sandbox
