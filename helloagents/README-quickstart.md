# HelloAgents（v9）Quickstart

> 目标：用 4 层最少真相源（SSOT）统一口径，再按意图生成可选模块文档；执行层用 `ledgers/**/ledger.csv + write_scope` 拆分到多会话并行。
> 环境要求：Python 3.11+（脚本依赖标准库 `tomllib`）。
> 命令约定：建议对 `<path-to-skill>` 与 `<project-root>` 加引号；Windows 推荐用 `python -X utf8`（其余平台也可用）。
> 建议：为避免生成运行产物（`__pycache__/`、`*.pyc`），可在运行脚本前设置 `PYTHONDONTWRITEBYTECODE=1`，或使用 `python -B`。

## 1) 创建方案包

在任意目录执行（但需正确传 `--path "<project-root>"`）：

```bash
python "<path-to-skill>/scripts/create_package.py" <feature> --path "<project-root>" --delivery-intent FULLSTACK --prototype-mode FRONTEND_AS_PROTOTYPE
```

> 二期提示：`create_package.py` 支持显式指定 `--integration-profile/--plan-topology/--package-size-mode`；FULLSTACK 新建包默认 `MINIMAL_REQUIRED + FLAT + DEFAULT`。`TREE` 可用于后续 `--expand-tree` 细化与 `outputs/plan-tree.html` 可视化（纯离线）。
> 详见：`../docs/helloagents-v9-二期升级方案/README.md`（二期字段联动、TREE、`outputs/plan-tree.html`、`--expand-tree`）。

默认会创建阶段 A 的 SSOT 骨架（不会一次性把前端/后端/对接/测试模块都生成出来）。

## 2) 先冻结 SSOT（必须）

依次完成（只写事实与冻结口径）：

- `tracks/product/requirement-source.md`
- `tracks/product/prd.md`
- `tracks/data/schema-baseline.md`
- `tracks/data/interaction-model.md`

（可选）如果你想先快速得到一份“data SSOT 草稿”（仍需你确认/补齐），可运行：  
`python "<path-to-skill>/scripts/draft_ssot.py" <package> --path "<project-root>"`  
确认写入再加：`--apply --yes`（可选：`--ask` 追问表级动作，可叠加 `--ask-default-recommended` 回车采用推荐值；`--strict` 要求 schema-migration 有 DDL 或 `NO_SCHEMA_CHANGE=YES`；`--recommend prompt|heuristic` 使用本地提示词规则推理）

## 2.5) 需求评分（>=9）后，进入阶段 E 选择模块（推荐第二会话）

```bash
python "<path-to-skill>/scripts/continue_package.py" <package> --path "<project-root>"

# 选择并执行（多选）
python "<path-to-skill>/scripts/continue_package.py" <package> --path "<project-root>" --select ui,frontend,backend --apply

# 或手工推进
python "<path-to-skill>/scripts/advance_phase.py" <package> --path "<project-root>" --to E --score 9 --enable frontend/static,backend/implementation
```

## 3) 校验门禁

```bash
python "<path-to-skill>/scripts/validate_package.py" <package> --path "<project-root>"
```

常用强门禁：

- 开工前（要求 write_scope 已填写且可判重）：`python "<path-to-skill>/scripts/validate_package.py" <package> --path "<project-root>" --require-executable`
- 交付前（DONE 行追溯字段齐全 + task_node_id 全局不重复 + SSOT 不得残留 HA_AUTO_DRAFT 草稿区块）：`python "<path-to-skill>/scripts/validate_package.py" <package> --path "<project-root>" --require-finalized`
- （可选）质量门禁（反西瓜六步结构 + evidence 回链）：`python "<path-to-skill>/scripts/validate_package.py" <package> --path "<project-root>" --require-finalized --require-quality-gates`

## 4) 生成执行视图与台账

```bash
python "<path-to-skill>/scripts/harden_package.py" <package> --path "<project-root>"
```

说明：该命令会刷新：

- `outputs/task.md`（总览视图）
- `outputs/plan-tree.html`（树状可视化：`FLAT`=模块平铺；`TREE`=按 `task_node_id` 层级）
- `ledgers/index.md`（台账索引）
- `outputs/tasks/**`（模块分片视图：自动注入 `ledger_id/task_node_id/traceId/state/write_scope/upstream_freeze_refs`）

## 5) 多会话并行执行（不 spawn 子代理）

- 每个会话只认领一本 `ledgers/**/ledger.csv`，严格遵守其 `write_scope`
- 共享文件（`manifest.md`、`outputs/task.md`、`tracks/acceptance/release-gate.md` 等）只由主控会话串行回写
- 每次提交前建议做越界检查：`python "<path-to-skill>/scripts/check_write_scope_diff.py" <package> --path "<project-root>" --ledger <ledger_id>`

## 5.5) 对接与测试（按门禁生成）

```bash
# （可选，FULLSTACK）阶段 F/G：可提前生成单端验收台账
python "<path-to-skill>/scripts/continue_package.py" <package> --path "<project-root>" --select test_frontend,test_backend --apply

# 阶段 G：仅 FULLSTACK；前端静态页 + 后端实现都完成后才允许生成对接模块
python "<path-to-skill>/scripts/advance_phase.py" <package> --path "<project-root>" --to G

# 阶段 H：最后验收（FULLSTACK=联调验收；单端 intent=单端验收）
python "<path-to-skill>/scripts/advance_phase.py" <package> --path "<project-root>" --to H
```

（可选，二期 TREE）按模板展开细粒度任务（默认 dry-run；仅 `--apply --yes` 写入 ledger 并自动 harden）：  
`python "<path-to-skill>/scripts/continue_package.py" <package> --path "<project-root>" --expand-tree integration`  
`python "<path-to-skill>/scripts/continue_package.py" <package> --path "<project-root>" --expand-tree integration --apply --yes`

## 5.6) （可选）阶段4：总验收审查

> 仅在显式要求时生成；门禁：阶段3（测试验收台账）完成后才允许启用。

```bash
python "<path-to-skill>/scripts/continue_package.py" <package> --path "<project-root>" --select final_review --apply
```

## 6) 维护脚本（可选）

```bash
python "<path-to-skill>/scripts/list_packages.py" --path "<project-root>"
python "<path-to-skill>/scripts/check_bindings.py" --all-modes
python "<path-to-skill>/scripts/run_regression_chain.py" --cleanup
```

提示：维护脚本参数以 `python "<path-to-skill>/scripts/<script>.py" --help` 为准；如需归档/JSON 输出/自定义 workspace/KB 写入计划，请先查看 `--help` 与 `references/kb.md`。

## 6.5) （可选）初始化知识库（wiki/CHANGELOG/history）

> 说明：知识库是“索引与可追溯入口层”，不替代方案包与执行台账；脚本只做纯文件操作。

```bash
python "<path-to-skill>/scripts/upgradewiki.py" --init --path "<project-root>"
python "<path-to-skill>/scripts/upgradewiki.py" --scan --path "<project-root>"
python "<path-to-skill>/scripts/upgradewiki.py" --backup --path "<project-root>"
python "<path-to-skill>/scripts/upgradewiki.py" --write "<plan.json>" --path "<project-root>"
```

模板真相源：`helloagents-templates/`（wiki/changelog/history/project）。


## 7) 参考入口（推荐）

- `references/index.md`：参考索引（从这里开始）
- `references/commands.md`：命令路由（中文意图 → 脚本入口）
- `references/scoring.md`：`@requirement_score` 评分口径（Phase E+ 门禁）
- `references/decision-id.md`：决策ID约定（关键取舍可追溯）
- `references/memory-protocol.md`：记忆层协议（可选）
- `references/handoff.md`：交接协议（可选）

（可选，二期 TREE）同包内智能拆分（默认 dry-run；仅 `--apply --yes` 写入；`--recommend prompt|heuristic`，其中 `prompt` 会先读取 SSOT 真相源再推理拆分；可用 `--split-profile tight|normal|deep` 控制粒度）：  
`python "<path-to-skill>/scripts/continue_package.py" <package> --path "<project-root>" --smart-split-tree INT-FE-BE-001`  
`python "<path-to-skill>/scripts/continue_package.py" <package> --path "<project-root>" --smart-split-tree INT-FE-BE-001 --recommend heuristic --split-profile deep --max-children 6 --apply --yes`

（可选，二期增强）创建子方案包（可多级；默认 dry-run；`--apply --yes` 才写入并回链父包）：  
`python "<path-to-skill>/scripts/create_subpackage.py" child-feature --path "<project-root>" --parent-package <package> --parent-task-node-id INT-FE-BE-001 --parent-ledger-id integration/fe-be`  
`python "<path-to-skill>/scripts/create_subpackage.py" child-feature --path "<project-root>" --parent-package <package> --parent-task-node-id INT-FE-BE-001 --parent-ledger-id integration/fe-be --child-plan-topology TREE --apply --yes`
