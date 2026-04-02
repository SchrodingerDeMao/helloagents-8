# Plan B：lane 并行补丁模式（主代理合入/验收/提交）

> 目标：在不牺牲“口径一致性/可追溯/可回滚”的前提下，把实现吞吐尽量下放给多个子代理并行完成；主代理只做：拆分/门禁/验收/合入/测试/提交。

## 内容一览

- 适用与不适用
- 产物与目录约定（强制）
- lane 约定（用 owner 字段表达）
- lane 数量与复杂度映射（建议默认）
- 模型与推理强度（可配置，但不是“运行中动态改”）
- 标准执行流程（主代理编排）
- 常见失败模式与对策（精简版）

## 适用与不适用

适用（满足越多越好）：
- 任务能按 **文件所有权** 强切分（lane 之间文件 glob 不重叠）
- 接口契约/共享类型/权限点已冻结（或明确为主代理独占串行资源）
- 你追求吞吐，但仍希望“commit 前强门禁”

不适用（命中任一建议不要用 Plan B）：
- 多 lane 必须同时修改同一批共享文件（同一 DTO/枚举/全局配置/核心流程）
- 需求口径尚未收口，仍大量 `[?]` 待确认
- 你希望子代理直接并发改同一份 SSOT（同一个 issues CSV）并自行提交

## 产物与目录约定（强制）

1) **SSOT（唯一状态源）**：一份 master issues CSV（用于状态、验收、refs）
- 路径：`issues/<timestamp>-<slug>.csv`（由 `scripts/export_plan_to_issues_csv.py` 生成，默认调用内置 mjs）
- 写权限：**只允许主代理写回**（避免并发写冲突与状态漂移）

2) **lane worklist（工作清单，非状态源）**：多份 lane CSV（给每个 lane 子代理作为输入）
- 路径建议：`issues/lanes/<timestamp>-<slug>/lane-<name>.csv`
- 内容：从 master issues CSV 按 `owner` 过滤得到
- 写权限：默认只读（允许重生成；不作为状态源）

> 为什么要区分 SSOT 与 worklist：这样可以让多个 lane 子代理并发工作，但不会并发写同一个 CSV 文件，降低冲突与“主代理还得花时间解决台账冲突”的吞吐损耗。

## lane 约定（用 owner 字段表达）

建议固定 owner 枚举（便于过滤与统计）：
- `FE#1`、`FE#2`：前端 lane
- `BE#1`、`BE#2`：后端 lane
- `MAIN`：主代理串行资源（契约/共享类型/全局配置/测试/合入/提交/SSOT 更新）

master issues CSV 的关键字段使用方式：
- `area`：`frontend|backend|both`（来自 plan-to-issues 自动识别，可手工修正）
- `owner`：按 lane 固定分配（Plan B 的核心）
- `refs`：必须带 `path:line`；证据不足就先写“定位任务”或标记待确认

## lane 数量与复杂度映射（建议默认）

- `TWEAK`：`MAIN`（0~1 个 lane，通常不值得并行）
- `LIGHT`：`FE#1 + BE#1`（2 lanes，足够）
- `STANDARD`：`FE#1 + FE#2 + BE#1 + BE#2`（4 lanes；仍保留 `MAIN` 串行资源）

> 注意：并行度不是越高越好；如果 lane 之间边界不清晰，并行会把问题从“实现”转移成“冲突协调”。

## 模型与推理强度（可配置，但不是“运行中动态改”）

- 你可以在每个 role 的 `config_file` 里指定：`model = "<model-id>"`、`model_reasoning_effort = "low|medium|high"`。
- 这些配置在“启动该 agent thread”时生效；**同一个 agent 运行过程中不会因为你在对话里说一句话就自动改成另一个推理强度**。
- 所谓“动态”，通常指：主代理按 issue 难度选择不同的 role（例如准备两套 lane role：`ha_lane_frontend_fast`（low/medium）与 `ha_lane_frontend_precise`（high）），而不是在同一个 role 上临时切换。

## 标准执行流程（主代理编排）

### Step 0：规划阶段就写死 lane 分配（必做）

1. 产出方案包：`helloagents/plan/<pkg>/why.md|how.md|task.md`
2. 要求 task 粒度：优先使用 `### 1.1 ...` 子标题（一条 checkbox 对应一条 issue）
3. 生成 master issues CSV（快照）：用 `scripts/export_plan_to_issues_csv.py`
4. 主代理在 master issues CSV 中填写 `owner`（以及必要的 `area/refs` 修正）

### Step 1：生成 lane worklist（必做）

按 `owner` 从 master issues CSV 过滤生成 worklist（示例）：
- `lane-fe-1.csv`：owner=FE#1
- `lane-fe-2.csv`：owner=FE#2
- `lane-be-1.csv`：owner=BE#1
- `lane-be-2.csv`：owner=BE#2

可用 PowerShell（手工）或脚本化（推荐）完成；worklist 可随时重生成。

### Step 2：并行 spawn lane 子代理（必做）

建议 2 种并行方式（二选一）：

1) **常规并行（通用）**：逐个 `spawn_agent(agent_type=ha_lane_*)`，各自读自己的 worklist
2) **jobs 扇出（可选）**：若运行模式/版本支持 `spawn_agents_on_csv`，可把 worklist 行作为 job item 批量扇出

### Step 3：lane 子代理的输出（强制格式）

每条 issue 完成后，lane 子代理必须输出：

```text
【issue_id】...
【结论】1-3 句
【修改文件】<path 列表>
【补丁/修改要点】最小 diff（或逐文件说明）
【自检】回读关键片段/关键路径，说明为何满足 acceptance_criteria
【风险/依赖】若需要 MAIN 串行资源（契约/共享文件）必须显式声明
```

禁止行为（lane 子代理）：
- 禁止写 master issues CSV（SSOT）
- 禁止跑测试/构建/回归（由主代理串行执行）
- 禁止 git push；是否允许 commit 取决于你的团队策略（默认不允许，避免把“门禁”后移）

### Step 4：主代理合入与验收（必做）

主代理对每条 issue 做最小门禁：
- 看 diff / 回读关键片段
- 跑最小相关验证（测试/构建/冒烟）
- 更新 master issues CSV 的状态字段（SSOT）
- 生成记忆体/索引（可选按交付模式）
- `git commit`（建议“一条 issue 一个 commit”，便于回滚与审计）

## 常见失败模式与对策（精简版）

- 失败：lane 之间改到同一个文件 → 对策：强制“文件所有权 globs 不重叠”，共享文件归 MAIN
- 失败：子代理输出缺证据/口径漂移 → 对策：强制 `refs`/回读片段；不确定写 `[?]` 转 MAIN
- 失败：并行度高导致主代理验收成为瓶颈 → 对策：降低 lanes；提高 issue 粒度质量（更少返工）
