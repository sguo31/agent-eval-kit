"""批量采集：读任务族 -> 跑 N 次 -> 落 JSONL -> 出概览。

W1 只求「无一条因程序异常中断」；通过率是 W3 的事。
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import yaml

from agent.loop import run_case
from agent.models import build_model, load_dotenv
from runner.trace import read_jsonl, write_jsonl


def load_cases(path: str) -> list[dict]:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    family = data.get("family", "")
    cases = data.get("cases", [])
    for case in cases:
        case.setdefault("family", family)
    return cases


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="批量采集 Agent 轨迹")
    parser.add_argument("--tasks", required=True, help="任务族 yaml 路径")
    parser.add_argument("--model", default="stub", choices=["stub", "cloud"])
    parser.add_argument("--times", type=int, default=1, help="每条用例跑几次")
    parser.add_argument("--limit", type=int, default=0, help="只跑前 N 条，0 为全量")
    parser.add_argument("--out", default="traces/w1.jsonl")
    args = parser.parse_args(argv)

    load_dotenv()
    cases = load_cases(args.tasks)
    if args.limit:
        cases = cases[: args.limit]

    model = build_model(args.model)
    started = time.perf_counter()
    traces, failures = [], []

    for case in cases:
        for run in range(1, args.times + 1):
            try:
                traces.append(run_case(case, model, run=run))
            except Exception as exc:  # 采集脚本自己崩了，必须点名到用例
                failures.append(f"{case['id']}#{run}: {type(exc).__name__}: {exc}")

    count = write_jsonl(args.out, traces)
    elapsed = round(time.perf_counter() - started, 2)
    avg_steps = round(sum(len(t["steps"]) for t in traces) / len(traces), 2) if traces else 0

    print(f"用例 {len(cases)} 条 x {args.times} 次 -> 轨迹 {count} 条，用时 {elapsed}s")
    print(f"平均步数 {avg_steps}；程序级中断 {len(failures)} 条")
    for line in failures:
        print("  中断:", line)
    print(f"已写入 {args.out}")
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(main())
