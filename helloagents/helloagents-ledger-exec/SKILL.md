---
name: helloagents-ledger-exec
description: HelloAgents v9 台账执行（ledger-exec）：以 `ledgers/**/ledger.csv` 为状态主源，单会话认领单本台账并遵守 `write_scope`；适用于多会话并行推进时的单模块落地、状态更新与 harden 刷新。
---

# HelloAgents v9 - Ledger Exec（单台账执行）

> 路径约定（强制）：本文示例中的 `<path-to-skill>` 固定指向主技能 `helloagents` 的根目录（包含 `scripts/`、`references/`、`vendor/`、`helloagents-templates/`），例如：`.../skills/helloagents`；不要指向当前子技能目录。

## 目标

- 在不打架的前提下，让多个会话并行推进：每会话只写自己台账 `write_scope` 内的文件。
- 让执行状态可追溯：以 `ledgers/**/ledger.csv` 为主源更新 `state/evidence_id/notes` 等字段。
- 执行后刷新总览：用 `harden_package.py` 更新 `outputs/task.md` 与 `ledgers/index.md` 自动区块。

## 推荐步骤（单台账）

1) 选择你要认领的台账
- 从 `outputs/task.md` 的“可执行模块”索引进入对应的 `outputs/tasks/**` 分片与 `ledgers/**/ledger.csv`。

2) 填写并冻结 `write_scope`（开工前必做）
- 按 `<path-to-skill>/references/write-scope.md` 填写台账内所有行的 `write_scope`（目录项用 `/` 结尾、用 `|` 分隔）。
- 运行强校验：`python "<path-to-skill>/scripts/validate_package.py" <package> --path "<project-root>" --require-executable`

3) 执行与回写（只在 write_scope 内写代码/文档）
- 在 ledger 里把行状态从 `TODO -> DOING -> DONE`（或 `BLOCKED/SKIPPED`）更新到真实进度。
- `evidence_id` / `deliverable_refs` / `notes` 只写可复现证据与定位，禁止写入敏感信息。

3.1) 写入越界检查（推荐，每次提交前）
- 运行：`python "<path-to-skill>/scripts/check_write_scope_diff.py" <package> --path "<project-root>" --ledger <ledger_id>`
- 作用：用 `git diff/status` 检查当前改动是否越过本台账 `write_scope`；并阻断非 `meta` 台账修改保留文件（`manifest.md` / `outputs/task.md` / `tracks/acceptance/release-gate.md` / `ledgers/index.md`）。

4) 刷新总览（主控会话或协调后执行）
- `python "<path-to-skill>/scripts/harden_package.py" <package> --path "<project-root>"`

## 技能联动（自动）

- 每个模块的任务分片（`outputs/tasks/**`）已包含 `技能联动（自动）` 区块：执行时必须按该区块叠加相关技能规则（用于专业性与回归风险控制）。
- 意图识别主源：`manifest.md` 的 `@frontend_stack` / `@backend_stack`（缺省为 UNKNOWN；建包时可用 `create_package.py --frontend-stack/--backend-stack` 显式指定）。
- Vue 前端（`@frontend_stack=VUE`）：叠加 `helloagents-v9-review-vue-frontend-sop`（只读自检）与 `helloagents-v9-vue-testing-best-practices`（测试最佳实践）。
- Java 后端（`@backend_stack=JAVA`）：叠加 `helloagents-v9-java-springboot-sop`（实现 SOP）与 `helloagents-v9-review-java-backend-sop`（只读自检）。
- `hello-auditkit` 仅作为内置审计工具，不做任何自动关联绑定。

## 强制门禁

- 禁止跨台账写共享文件：`manifest.md`、`outputs/task.md`、`tracks/acceptance/release-gate.md`、`ledgers/index.md` 默认只允许主控会话写。
- 任一台账 `write_scope` 与其它台账出现同项或前缀包含关系，必须 hard fail（用 `validate_package.py --require-executable` 阻断）。
- 最终宣称“完成/可交付”前，主控会话应运行：`python "<path-to-skill>/scripts/validate_package.py" <package> --path "<project-root>" --require-finalized`，确保 DONE 行的追溯字段（`traceId/evidence_id/deliverable_refs`）已补齐且 `task_node_id` 跨台账不重复。
