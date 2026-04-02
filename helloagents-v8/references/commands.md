# 命令路由（HelloAgents_v8）

## 命令总览

> 命令示例中的 `{SCRIPT_DIR}` 表示 `helloagents-v8/scripts` 的绝对路径；复制命令前请先替换成你本机实际路径。
> 与执行模式相关的统一口径（无原型阶段别名、状态主源模式、`ledger` 预留语义）统一以 `state.md` 的“统一执行口径（SSOT）”章节为准。
> 注意：本文件是“命令路由/入口映射”的说明性文档，不作为执行口径/门禁的仲裁源；完整 SSOT 请以 `state.md` 与 `package.md`（以及主入口 `SKILL.md`）为准。

| 命令 | 路径 | 说明 |
|---|---|---|
| `~auto` | evaluate → (tweak 或 analyze→design→develop) | 全授权执行 |
| `~ship` | evaluate → (tweak 或 analyze→design→develop) | 闭环交付执行（同步知识库 + 记忆体 + 本地提交准备；真正 commit 前仍需确认） |
| `~plan` | evaluate → (analyze) → design | 生成方案包，并输出阶段化执行视图 |
| `~plan2csv` | design/develop | 方案包导出为 `issues/*.csv` |
| `~exec` | develop | 默认执行模式：消费方案包与 `outputs/task.md` |
| `~exec --mode csv` | develop | CSV 执行模式：消费 master CSV 单条或多条 issue |
| `~exec --mode ledger` | develop | 预留模式，仅占位；当前不进入真实执行/真实回写 |
| `~init` | kb | 初始化知识库 |
| `~upgrade` | kb | 升级知识库结构 |
| `~clean` | package | 清理遗留方案包 |
| `~test` | develop | 执行测试 |
| `~review` | develop | 代码审查 |
| `~commit` | commit | 本地提交（需确认，可选推送） |
| `~validate` | kb/package | 校验知识库与方案包 |
| `~rollback` | develop/package | 回滚最近变更 |
| `~help` | current stage | 显示命令帮助 |

> 说明：本表“路径”列是命令路由/能力域说明，不等同于 `CURRENT_STAGE` 枚举值；其中 `package / commit / current stage` 都是说明性路由词，不是状态机中的合法阶段代码。

> 说明：当前没有独立的 `~history` 命令；归档 `history/` 属于 develop 收尾后的串行动作。

## 命令实现入口映射（当前已落地）

> HelloAgents_v8 把“命令”视为统一路由词，并不要求每条命令都绑定独立脚本；但每条命令都必须能落到唯一脚本入口或唯一流程文档。

| 命令 | 入口类型 | 当前唯一入口 | 最小执行说明 |
|---|---|---|---|
| `~auto` | 流程文档 | `../SKILL.md#工作流` | 走 `evaluate → tweak 或 analyze→design→develop` 的全链路默认流程。 |
| `~ship` | 流程文档 | `../SKILL.md#工作流` | 与 `~auto` 同链路，但 develop 收尾后必须补知识库、记忆体与本地提交准备。 |
| `~plan` | 流程文档 | `../SKILL.md#工作流` | 只走 `evaluate → analyze → design`，不直接进入正式实现。 |
| `~plan2csv` | 脚本 | `../scripts/export_plan_to_issues_csv.py` | 默认优先导出最新 `plan_v2` 方案包；无可用 v2 时回退 legacy `plan`；底层工具脚本为 `../scripts/helloagents_plan_to_issues_csv.mjs`（维护/调试直连，不作为默认入口）；完整参数与边界见 `rules/tools.md` 中的 `export_plan_to_issues_csv.py`。 |
| `~exec` | 流程文档 | `../helloagents-v8-develop/SKILL.md` | 默认消费方案包与 `outputs/task.md`，共享状态源写回仍走显式同步脚本。 |
| `~exec --mode csv` | 脚本 | `../scripts/csv_exec/execute_issue_from_csv.py` / `../scripts/csv_exec/execute_issue_from_csv.mjs` | 以 master CSV 为当前执行会话状态主源。 |
| `~exec --mode ledger` | 规则文档 | `state.md#统一执行口径（SSOT）` | 仅预留语义，不进入真实执行与真实回写。 |
| `~init` | 脚本 | `../scripts/upgradewiki.py --init` | 纯文件结构初始化；无脚本时降级到 `../helloagents-v8-kb/SKILL.md` 与 `rules/noscript.md`。 |
| `~upgrade` | 脚本 | `../scripts/upgradewiki.py --scan/--backup/--write` | 仅升级知识库结构与模板，不替代内容分析。 |
| `~clean` | 流程文档 + 脚本 | `package.md#遗留方案处理` | 先 `../scripts/list_packages.py` 枚举，再用 `../scripts/migrate_package.py` 归档确认可清理的方案包。 |
| `~test` | 流程文档 | `../helloagents-v8-develop/SKILL.md` | 以当前方案包 `tracks/test/test-cases.md`、`tracks/test/test-procedure.md` 与仓库原生测试命令为唯一执行入口。 |
| `~review` | 流程文档 | `../../helloagents-v8-codex-adapter/examples/agents/ha-reviewer.toml` | 代码/实现审查走 `review-general-sop`；提示词/技能/MCP/agents/hooks/memory 审计自动切到 `hello-auditkit`。 |
| `~commit` | 流程文档 | `commit.md` | 只负责本地提交准备与确认后的提交，不替代开发/测试/验收。 |
| `~validate` | 脚本 | `../scripts/validate_package.py` | 知识库结构校验可配合 `../scripts/upgradewiki.py --scan`，方案包结构/门禁以本脚本为主。 |
| `~rollback` | 流程文档 | `tracks/acceptance/release-gate.md` | 以当前方案包的回滚说明、风险残留与仓库原生回滚策略为唯一入口，平台不内置独立回滚脚本。 |
| `~help` | 流程文档 | `index.md` | 快速上手补充可看 `../README-quickstart.md`，但统一导航入口以 `index.md` 为准。 |

## 中文意图速查（无需 `~` 命令）

| 中文表述（示例） | 推荐路由 | 备注 |
|---|---|---|
| “先评估一下/打分/评审/需求澄清” | `evaluate` | 默认不读代码 |
| “帮我出方案/生成方案包/写 why-how-task/技术方案（先别实现）” | 等价 `~plan` | `evaluate → analyze → design` |
| “导出总台账/plan 转 issues csv/生成可执行 csv” | 等价 `~plan2csv` | 默认使用最新方案包，可传入指定包路径 |
| “开始实现/直接改代码/修复并提交” | `develop` | 仍需显式授权“确认开始实现”或用 `~auto/~ship` |
| “按 CSV 做/切到 CSV 执行/做某个 issue 行” | `~exec --mode csv` | 进入 `CSV_MASTER` 会话语义 |

## `~exec` 三态入口（两种可执行 + 一种预留）

### 默认执行模式（`~exec`）

- 以方案包为主入口
- 默认 `TASK_MASTER`
- 人类主视图是 `outputs/task.md`
- 共享状态源通过 `sync_task_and_csv_status.py` 显式同步

### CSV 执行模式（`~exec --mode csv`）

- 以 master CSV 为当前执行会话状态主源
- 单条 issue 协调入口：
  - `python -X utf8 "{SCRIPT_DIR}/csv_exec/execute_issue_from_csv.py" --csv issues/<file>.csv --id <HA...>`
  - `node "{SCRIPT_DIR}/csv_exec/execute_issue_from_csv.mjs" --csv issues/<file>.csv --id <HA...>`
- 记忆体生成：
  - `python -X utf8 "{SCRIPT_DIR}/csv_exec/kb_memory_from_csv.py" --csv issues/<file>.csv --id <HA...> --update-index`
  - `node "{SCRIPT_DIR}/csv_exec/kb_memory_from_csv.mjs" --csv issues/<file>.csv --id <HA...> --update-index`
- commit message 生成：
  - `python -X utf8 "{SCRIPT_DIR}/csv_exec/commit_message_from_csv.py" --csv issues/<file>.csv --id <HA...> --out .git/commit-msg.txt`
  - `node "{SCRIPT_DIR}/csv_exec/commit_message_from_csv.mjs" --csv issues/<file>.csv --id <HA...> --out .git/commit-msg.txt`

### Ledger 预留模式（`~exec --mode ledger`）

- 当前仅保留术语与命令占位，不进入真实执行
- 不允许真实写回 `task / CSV / release-gate`
- 统一语义以 `state.md#统一执行口径（SSOT）` 为准

## task / CSV 状态同步入口

- 当前不新增 `~syncstatus` 这类快捷命令；共享状态源回写统一走显式脚本，避免隐式双写。
- 适用边界：以下命令只适用于 **v2 方案包**（要求 `<plan-v2-dir>/outputs/task.md` 已存在）；legacy `helloagents/plan/*` 请先迁移到 `plan_v2`，或仅走读取/迁移兼容链路。
- `task -> csv` dry-run：`python -X utf8 "{SCRIPT_DIR}/sync_task_and_csv_status.py" <plan-v2-dir> --path <repo> --csv issues/<file>.csv --from task --to csv --dry-run`
- `task -> csv` 写回：`python -X utf8 "{SCRIPT_DIR}/sync_task_and_csv_status.py" <plan-v2-dir> --path <repo> --csv issues/<file>.csv --from task --to csv --conflict-policy prefer-task`
- `csv -> task` dry-run：`python -X utf8 "{SCRIPT_DIR}/sync_task_and_csv_status.py" <plan-v2-dir> --path <repo> --csv issues/<file>.csv --from csv --to task --dry-run`
- `csv -> task` 写回：`python -X utf8 "{SCRIPT_DIR}/sync_task_and_csv_status.py" <plan-v2-dir> --path <repo> --csv issues/<file>.csv --from csv --to task --conflict-policy prefer-csv`
- `csv -> release-gate`：`python -X utf8 "{SCRIPT_DIR}/sync_task_and_csv_status.py" <plan-v2-dir> --path <repo> --csv issues/<file>.csv --from csv --to release-gate --dry-run`

## 命令边界

- 不再推荐通过任何旧外置 CSV 技能名触发执行。
- 不再主推外部 prompt 作为 CSV 执行主入口。
- `--tool-script` 仅保留给 `export_plan_to_issues_csv.py` 的包内维护覆盖，不接受外部技能脚本路径。
