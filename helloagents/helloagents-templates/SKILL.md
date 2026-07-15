---
name: helloagents-templates
description: HelloAgents v9 模板与输出格式集合：为方案包 `tracks/**`、`outputs/**`、`ledgers/**` 以及知识库 `wiki/*` 提供模板导航与典型落点说明。Use when 你需要确认模板落点、统一输出格式、或修改 `*-template.*` 并验证脚本生成结果（`create_package.py`/`harden_package.py`）。
---

# 文档模板集合（HelloAgents v9）

> 本 SKILL 只负责“模板导航 + 选择建议”。模板真相源在当前目录下的 `*-template.*` 文件中。
> 若本文与模板文件内容不一致，以模板文件为准。
> 路径约定（强制）：本文示例中的 `<path-to-skill>` 固定指向主技能 `helloagents` 的根目录（包含 `scripts/`、`references/`、`vendor/`、`helloagents-templates/`），例如：`.../skills/helloagents`；不要指向当前子技能目录。
>
> 二期提示：仓库已包含 `*-minimal-template.*` 与 `tree-expand-*.csv`（TREE 展开）模板；脚本会按 `@integration_profile/@plan_topology` 与 `continue_package.py --expand-tree` 选择使用，并遵守“不静默回退/不自动覆写”的约束。

## 何时使用

- 需要确认某个模板文件应该落到哪里（tracks/outputs/ledgers）。
- 需要修改模板，并希望知道修改会影响哪些脚本与哪些输出文件。
- 需要统一当前文档输出格式（例如：任务分片/台账字段一致性）。

## 何时不使用

- 你只是要创建方案包：优先使用 `<path-to-skill>/scripts/create_package.py`。
- 你只是要刷新 `outputs/task.md` 与 `ledgers/index.md`：优先使用 `<path-to-skill>/scripts/harden_package.py`。

## 模板清单（按典型落点）

> 说明：
> - 方案包模板的典型落点以 `helloagents/plan/<package>/` 为基准。
> - 知识库模板的典型落点以 `helloagents/` 为基准（例如 `helloagents/wiki/*`、`helloagents/CHANGELOG.md`）。

### 0) 知识库（wiki / changelog / history）
- `project-template.md` → `project.md`
- `changelog-template.md` → `CHANGELOG.md`
- `history-index-template.md` → `history/index.md`
- `wiki-overview-template.md` → `wiki/overview.md`
- `wiki-arch-template.md` → `wiki/arch.md`
- `wiki-api-template.md` → `wiki/api.md`
- `wiki-data-template.md` → `wiki/data.md`
- `wiki-module-template.md` → `wiki/modules/<module>.md`
- `wiki-memories-index-template.md` → `wiki/memories/index.md`
- `wiki-memory-template.md` → `wiki/memories/<module>/<id>_<slug>.md`

### 1) manifest
- `manifest-template.md` → `manifest.md`

### 2) SSOT（硬门禁）
- `tracks-product-requirement-source-template.md` → `tracks/product/requirement-source.md`
- `tracks-product-prd-template.md` → `tracks/product/prd.md`
- `tracks-data-schema-baseline-template.md` → `tracks/data/schema-baseline.md`
- `tracks-data-interaction-model-template.md` → `tracks/data/interaction-model.md`

### 3) 产品 / UX 辅助轨道
- `tracks-product-business-flow-template.mmd` → `tracks/product/business-flow.mmd`
- `tracks-ux-interaction-flow-template.mmd` → `tracks/ux/interaction-flow.mmd`
- `tracks-data-interaction-model-template.md` → `tracks/data/interaction-model.md`
- `tracks-product-parent-ref-block-template.md` → 子包 `tracks/product/requirement-source.md` 内的 `HA_PARENT_REF` 继承锚点块（由 `create_subpackage.py` 注入）
### 4) 可选模块（按 manifest）
- 后端：`tracks-backend-api-spec-template.md` → `tracks/backend/api-spec.md`
- 前端：`tracks-frontend-implementation-and-interaction-template.md` → `tracks/frontend/implementation-and-interaction.md`
- 对接（二期分级）：`tracks-integration-fe-be-contract-template.md`（STANDARD）/ `tracks-integration-fe-be-contract-minimal-template.md`（MINIMAL_REQUIRED）→ `tracks/integration/fe-be-contract.md`（按 `@integration_profile` 选择）
- UI：`tracks-ui-prototype-spec-template.md` / `tracks-ui-prototype-delivery-template.md` → `tracks/ui/*`
- 测试：`tracks-test-test-cases-template.md` / `tracks-test-test-procedure-template.md` → `tracks/test/*`
- 验收：`tracks-acceptance-release-gate-template.md` → `tracks/acceptance/release-gate.md`
- 总验收审查（可选，阶段4）：`ledger-meta-final-review-template.csv` / `tasks-meta-final-review-template.md` → `ledgers/meta/final-review/ledger.csv` + `outputs/tasks/meta/final-review-task.md`

### 5) 人类总览输出
- `outputs-why-template.md` → `outputs/why.md`
- `outputs-how-template.md` → `outputs/how.md`
- `outputs-task-template.md` → `outputs/task.md`（自动区块由 harden 刷新）

### 6) 模块任务分片（outputs/tasks/**）
- `tasks-*-template.md` → `outputs/tasks/**/<module>-task.md`
- 对接模块（`integration/fe-be`，二期分级）：`tasks-integration-fe-be-template.md`（STANDARD）/ `tasks-integration-fe-be-minimal-template.md`（MINIMAL_REQUIRED）→ `outputs/tasks/integration/fe-be-task.md`（按 `@integration_profile` 选择）

### 7) 台账（ledgers/**/ledger.csv）
- `ledger-*-template.csv` → `ledgers/**/ledger.csv`
- 对接模块（`integration/fe-be`，二期分级）：`ledger-integration-fe-be-template.csv`（STANDARD）/ `ledger-integration-fe-be-minimal-template.csv`（MINIMAL_REQUIRED）→ `ledgers/integration/fe-be/ledger.csv`（按 `@integration_profile` 选择）
- `ledgers-index-template.md` → `ledgers/index.md`（自动区块由 harden 刷新）

### 8) 对接交付物（执行态）
- 对接交接文档（二期分级）：`outputs-integration-fe-be-handoff-template.md`（STANDARD）/ `outputs-integration-fe-be-handoff-minimal-template.md`（MINIMAL_REQUIRED）→ `outputs/integration/fe-be-handoff.md`（按 `@integration_profile` 选择）

### 9) TREE 展开模板（二期）

> 用途：由 `continue_package.py --expand-tree <module|all>` 读取，用于把模块台账按“模板驱动”展开为子任务（默认 dry-run；`--apply --yes` 才写入）。  
> 约束：模板缺失/解析失败必须 hard fail（No Silent Fallbacks）。

- `tree-expand-data-schema-baseline-template.csv`
- `tree-expand-data-interaction-model-template.csv`
- `tree-expand-integration-fe-be-template.csv`（STANDARD）
- `tree-expand-integration-fe-be-minimal-template.csv`（MINIMAL_REQUIRED）
- `tree-expand-frontend-static-template.csv`
- `tree-expand-backend-implementation-template.csv`
- `tree-expand-test-frontend-acceptance-template.csv`
- `tree-expand-test-backend-acceptance-template.csv`
- `tree-expand-test-integration-acceptance-template.csv`
- `tree-expand-ui-prototype-template.csv`
- `tree-expand-ui-frontend-prototype-template.csv`
- `tree-expand-meta-final-review-template.csv`（可选；仅当启用 `meta/final-review` 时需要）

## 工作流（改模板时）

1. 明确你要改的是“模板”还是“方案包实例文件”。
2. 只修改最小必要模板文件，避免一次性改动整套模板。
3. 运行绑定一致性检查（建议覆盖所有组合）：
   - `python "<path-to-skill>/scripts/check_bindings.py" --all-modes`

## 验证方式（最小回归）

- `python "<path-to-skill>/scripts/check_bindings.py" --all-modes`
- `python "<path-to-skill>/scripts/create_package.py" --help`
- `python "<path-to-skill>/scripts/validate_package.py" --help`
- `python "<path-to-skill>/scripts/harden_package.py" --help`
