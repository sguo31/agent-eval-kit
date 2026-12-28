# agent-eval-kit

Agent 轨迹级评测与质量门禁工具链：**可复现、可校准、可拦截**。

## 解决什么问题

绝大多数 Agent 评测只看最终答案「对不对」，于是三件事说不清：

1. 模型升级后是变好了还是变差了——没有固定评测集和通过率基线，只有感觉。
2. 答案是蒙对还是按步骤做对——不看中间的工具选择、参数、顺序、错误恢复，就看不见链路上的问题。
3. 判分器自己可信吗——LLM 当裁判会受位置、长度、风格影响，不校准就不知道指标的可信边界。

这个仓库把三件事拆成一条流水线：**采集轨迹 → L1 规则断言 → L2 Judge 分档 → L3 与人工对齐校准 → CI 门禁拦截回退**。

## 怎么跑

```bash
# 1. 建环境（Windows 上裸 python 可能是 3.13，务必用 py -3.12）
py -3.12 -m venv .venv
.venv\Scripts\activate

# 2. 装依赖
pip install -e ".[dev]"

# 3. 自测（不联网）
pytest

# 4. 跑采集：先用 stub 确认链路，再用真模型跑基线
python -m runner.collect --tasks tasks/t01_file_ops.yaml --model stub --times 1 --out traces/stub_smoke.jsonl

cp .env.example .env        # 填 OPENAI_API_KEY / OPENAI_BASE_URL
python -m runner.collect --tasks tasks/t01_file_ops.yaml --model cloud --times 3 --out traces/t01_cloud.jsonl
```

工具沙箱默认 `./sandbox`，所有文件类工具都被限制在里面，越界路径会返回工具报错而不是执行。

## 当前进度（W1：12.28–01.03）

- [x] Day0 基建：Python 3.12 虚拟环境、依赖锁定入口、`.gitignore`、MIT 协议
- [x] 轨迹 schema 定版：`case_id / run / model / input / steps / final / usage / judge / human / meta`
- [x] 最小闭环：观察 → 决策 → 调用 → 回填，可落 JSONL
- [x] 任务族 t01 骨架 3 条（W2 扩到 8 族 × 25 条）
- [ ] 真模型首条轨迹（等 API Key）
- [ ] GitHub 公开仓库 + 首个 PR（等账号）

## 指标口径（先写死，后填数）

| 指标 | 定义 | 当前值 |
| --- | --- | --- |
| 用例规模 | 8 族 × 25 条 = 200 条，每条跑 3 次 | 3 条（骨架） |
| 通过率 | 3 次中至少 2 次全部断言通过的用例数 ÷ 200 | 未测 |
| Judge 一致率 | 分数完全相同的样本数 ÷ 120 | 未测 |
| Cohen's kappa | 同上样本，扣除偶然一致 | 未测 |
| 门禁拦截 | 3 个坏版本中被拦次数 ÷ 3 | 未接入 |
| 变异杀伤率 | 被杀变异数 ÷ 30 | 未做 |

分母写在表里只改分子——这是防「口径漂移」的唯一办法。

## 目录

```
agent-eval-kit/
├─ tasks/           # 任务族：输入 + 期望行为契约
├─ mcp_server/      # 被测对象：5 个工具 + 入参 schema（W2 包成 MCP）
├─ agent/           # 循环 + 模型客户端（stub / 云端 OpenAI 兼容）
├─ runner/          # 采集、轨迹 schema、报告
├─ graders/         # L1 规则、L2 Judge、L3 校准
├─ evalsets/        # 冻结的评测集与 CHANGELOG
├─ labels/          # 人工标注
├─ tests/           # pytest 工程
└─ traces/          # 轨迹产物（默认不进仓库）
```

## 一条重要的边界

`--model stub` 产生的轨迹**只证明链路通，不构成任何评测结论**。凡是写进报告、简历、讲稿的数字，必须来自 `--model cloud` 的真实采集，并注明模型名、日期、用例版本。
