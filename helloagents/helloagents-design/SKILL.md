---
name: helloagents-design
description: HelloAgents v9 设计/建包阶段：创建方案包骨架、冻结 4 层 SSOT（requirement-source→prd→schema-baseline→interaction-model），并按意图生成可选模块与 ledgers；适用于要开始新需求、或把需求收敛为可多会话并行推进的 ledger 方案包。
---

# HelloAgents v9 - Design（建包 + SSOT 冻结）

> 路径约定（强制）：本文示例中的 `<path-to-skill>` 固定指向主技能 `helloagents` 的根目录（包含 `scripts/`、`references/`、`vendor/`、`helloagents-templates/`），例如：`.../skills/helloagents`；不要指向当前子技能目录。

## 目标

- 用脚本创建 v9 方案包骨架（SSOT + 可选模块 + ledgers）。
- 先冻结 SSOT 4 份真相源文档，确保下游模块不反向猜字段/状态/流程。
- 通过 `validate_package.py` / `harden_package.py` 形成“可执行视图 + 可并行台账”。

## 推荐步骤（最短闭环）

1) 确认意图（写入 manifest）
- `@delivery_intent = FULLSTACK | FRONTEND_ONLY | BACKEND_ONLY`
- `@prototype_mode = SEPARATE | FRONTEND_AS_PROTOTYPE | SKIP`
- （可选，但推荐）`@frontend_stack = AUTO | VUE | UNKNOWN`、`@backend_stack = AUTO | JAVA | UNKNOWN`

2) 创建方案包骨架
- `python "<path-to-skill>/scripts/create_package.py" <feature> --path "<project-root>" --delivery-intent FULLSTACK --prototype-mode FRONTEND_AS_PROTOTYPE`
  - 如需显式指定栈：`--frontend-stack VUE|UNKNOWN --backend-stack JAVA|UNKNOWN`（不传则默认 AUTO 保守识别）

3) 冻结 SSOT（硬门禁，只写事实与冻结口径）
- `tracks/product/requirement-source.md`
- `tracks/product/prd.md`
- `tracks/data/schema-baseline.md`
- `tracks/data/interaction-model.md`

4) 校验结构门禁（允许 write_scope 仍为占位符）
- `python "<path-to-skill>/scripts/validate_package.py" <package> --path "<project-root>"`

5) 刷新执行视图（生成/更新自动区块）
- `python "<path-to-skill>/scripts/harden_package.py" <package> --path "<project-root>"`

## 技能联动（强制）

- 产出 `tracks/product/prd.md` 时，必须叠加使用 vendored：`<path-to-skill>/vendor/helloagents-v9-prd-generator/SKILL.md`（`helloagents-v9-prd-generator`），用其 workflow 生成/补齐 PRD 结构化内容。
- 需要原型或前端页面时（`@prototype_mode!=SKIP` 或启用 `frontend/static`），必须叠加使用 vendored：`<path-to-skill>/vendor/helloagents-v9-ui-ux-pro-max/SKILL.md`（`helloagents-v9-ui-ux-pro-max`），先产出设计系统，再把结论收敛到 `tracks/ui/*`、`tracks/ux/*`、`tracks/frontend/*`。
- `hello-auditkit` 仅作为内置审计工具，不做任何自动关联绑定。

## 关键约束（v9 强制）

- 下游模块（frontend/backend/ui/integration/test）必须是消费者：不得反向创造字段/状态/流程。
- 多会话并行只能按 ledger 拆分：一个会话一次只认领一本 `ledgers/**/ledger.csv`，并严格遵守其 `write_scope`。
- 共享文件（`manifest.md`、`outputs/task.md`、`tracks/acceptance/release-gate.md`、`ledgers/index.md`）只允许主控会话串行回写。
