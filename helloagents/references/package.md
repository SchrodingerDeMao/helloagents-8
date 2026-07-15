# 方案包结构（HelloAgents v9）

## 1. 路径规范

- 默认方案包目录：`helloagents/plan/YYYYMMDDHHMM_<feature>/`
- 历史归档（建议）：`helloagents/history/YYYY-MM/YYYYMMDDHHMM_<feature>/`

> 说明：v9 不再依赖旧版本的 `plan_v2` 结构；以本文件为唯一权威结构说明。

## 2. 目录结构（v9）

```text
manifest.md
tracks/
  product/
    requirement-source.md
    prd.md
    business-flow.mmd
  ux/
    interaction-flow.mmd
  data/
    schema-baseline.md
    schema-migration.sql
    interaction-model.md
  backend/                       # 条件生成：delivery_intent=BACKEND_ONLY|FULLSTACK
    api-spec.md
  frontend/                      # 条件生成：delivery_intent=FRONTEND_ONLY|FULLSTACK
    implementation-and-interaction.md
  integration/                   # 条件生成：delivery_intent=FULLSTACK
    fe-be-contract.md
  ui/                            # 条件生成：prototype_mode!=SKIP
    prototype-spec.md
    prototype-delivery.md
    prototype-assets/
  test/                          # 条件生成：与 delivery_intent 对齐（单端或联调）
    test-cases.md
    test-procedure.md
  acceptance/                    # 默认生成（作为最终放行真相源）
    release-gate.md
outputs/
  why.md
  how.md
  task.md
  plan-tree.html                # 二期：离线树状可视化（由 harden 生成/刷新）
  task-context/                 # 新增：任务级上下文包（由 harden 生成/刷新；用于蜂巢/独立会话执行）
    <ledger_id>/
      <task_node_id>.json
  tasks/
    data/
      schema-baseline-task.md
      interaction-model-task.md
    ui/
      prototype-task.md
      frontend-prototype-task.md
    frontend/
      static-task.md
    backend/
      implementation-task.md
    integration/
      fe-be-task.md
    test/
      frontend-acceptance-task.md
      backend-acceptance-task.md
      integration-acceptance-task.md
    meta/                       # 条件生成：阶段4（显式要求才生成）
      final-review-task.md
  integration/
    fe-be-handoff.md
ledgers/
  index.md
  data/
    schema-baseline/ledger.csv
    interaction-model/ledger.csv
  ui/
    prototype/ledger.csv
    frontend-prototype/ledger.csv
  frontend/
    static/ledger.csv
  backend/
    implementation/ledger.csv
  integration/
    fe-be/ledger.csv
  test/
    frontend-acceptance/ledger.csv
    backend-acceptance/ledger.csv
    integration-acceptance/ledger.csv
  meta/                          # 条件生成：阶段4（显式要求才生成）
    final-review/ledger.csv
deliverables/
  prototype/                     # 可选（手工目录）：如需独立原型工程时自行创建；当前脚本不自动生成
```

## 2.1 默认生成文件（phase A，最小集）

默认 `create_package.py --phase A --enabled-task-modules auto` 只生成 SSOT 基础文件 + data 两本台账（不生成实现/对接/测试模块）：

- `manifest.md`
- `tracks/product/requirement-source.md`
- `tracks/product/prd.md`
- `tracks/product/business-flow.mmd`
- `tracks/ux/interaction-flow.mmd`
- `tracks/data/schema-baseline.md`
- `tracks/data/schema-migration.sql`
- `tracks/data/interaction-model.md`
- `outputs/why.md` / `outputs/how.md` / `outputs/task.md`
- `tracks/acceptance/release-gate.md`
- `ledgers/index.md`
- `ledgers/data/schema-baseline/ledger.csv`
- `ledgers/data/interaction-model/ledger.csv`
- `outputs/tasks/data/schema-baseline-task.md`
- `outputs/tasks/data/interaction-model-task.md`

## 2.2 `outputs/task.md`（人类总览视图）

- 定位：`outputs/task.md` 是人类总览视图；当 `@execution_master=LEDGER_MASTER` 时，状态主源始终是 `ledgers/**/ledger.csv`。
- 自动区块：`scripts/harden_package.py` 会刷新 `outputs/task.md` 内的 `HA_AUTO` 自动区块；**不要**在自动区块内手工维护状态/进度。
- 手工区块：手工备注、`must_haves` 等需要人工维护的内容必须放在自动区块外；harden 不应覆盖这些内容。
- `must_haves`（目标反推验收约束）：
  - 落点：建议固定放在 `outputs/task.md` 的手工维护区块（不放在 `HA_AUTO` 内）。
  - 维护规则：脚本仅在区块缺失时可注入草稿模板；不得覆盖你已维护的内容。
  - 门禁策略：默认不纳入 `--require-quality-gates` 硬门禁（仅提示/参考），避免与执行门禁耦合过紧。

## 3. SSOT（最少上下文，硬门禁）

下游任何模块都是消费者；若 SSOT 变化，必须触发下游失效重生成。

SSOT 固定顺序：

1. `tracks/product/requirement-source.md`
2. `tracks/product/prd.md`
3. `tracks/data/schema-baseline.md`
4. `tracks/data/interaction-model.md`

REQ 草稿生成（requirements 模式）：当你需要从 PRD 快速生成 `HA_REQ_LIST` 草稿时，可使用：

- `python "<path-to-skill>/scripts/draft_ssot.py" <package> --path "<project-root>" --target requirements`
  - `package` 可以是方案包名（位于 `<project-root>/helloagents/plan/`），也可以直接传“方案包目录路径”。
  - 默认 dry-run；写入需 `--apply`（仅改 `tracks/product/requirement-source.md` 的 `HA_REQ_LIST` 区块；写入前会备份）。
  - 无 TTY 场景必须加 `--yes`，表示“精修按推荐动作自动确认”。
  - 示例（直接传方案包目录路径；dry-run；无 TTY）：`python "<path-to-skill>/scripts/draft_ssot.py" "<project-root>/helloagents/plan/YYYYMMDDHHMM_<feature>" --path "<project-root>" --target requirements --yes`
  - 示例（写入；无 TTY）：`python "<path-to-skill>/scripts/draft_ssot.py" "<project-root>/helloagents/plan/YYYYMMDDHHMM_<feature>" --path "<project-root>" --target requirements --apply --yes`

## 4. 可选模块门禁（v9）

### 4.1 `@delivery_intent`

- `FULLSTACK`：生成 `backend/implementation` + `frontend/static` + `integration/fe-be` + `test/integration-acceptance`（可选提前启用单端验收：`test/frontend-acceptance`、`test/backend-acceptance`）
- `FRONTEND_ONLY`：生成 `frontend/static` + `test/frontend-acceptance`
- `BACKEND_ONLY`：生成 `backend/implementation` + `test/backend-acceptance`

> test 的“默认生成项”必须与上述一致；不得出现 FRONTEND_ONLY 强制 integration。

### 4.2 `@prototype_mode`

- `SEPARATE`：生成 `ledgers/ui/prototype/**` 与对应 outputs/tasks 分片
- `FRONTEND_AS_PROTOTYPE`：生成 `ledgers/ui/frontend-prototype/**`（原型语义）与 `ledgers/frontend/static/**`（真实前端静态页）两本台账
- `SKIP`：不生成 `tracks/ui/**` 与 `ledgers/ui/**`

### 4.3 `@phase` + `@requirement_score`

阶段用于控制“可选模块何时允许生成/启用”，采用工程阶段 A-H：

- A-D：只允许 SSOT（`requirement-source -> prd -> schema-baseline -> interaction-model`）
- E：按意图选择并启用可选实现模块（`ui/*` / `frontend/static` / `backend/implementation`）
- F：执行实现模块台账；（可选）可提前启用并执行单端验收：`test/frontend-acceptance` / `test/backend-acceptance`（不依赖联调）
- G：前端静态页 + 后端实现完成后，才允许生成并执行 `integration/fe-be`
- H：根据单端或联调场景，最后生成并执行对应 `test/*` 验收台账

#### 4.3.1 “用户视图阶段 1-4” ↔ Phase A-H 映射

> “用户视图阶段”来自 `scripts/continue_package.py` / `scripts/harden_package.py` 的摘要展示，用于新会话快速判断“现在该做什么”；执行真相源仍以 `@phase` + `ledgers/**/ledger.csv` 完成度为准。

| 用户视图阶段 | 对应 Phase（`@phase`） | 主要门禁/判定 | 典型动作 |
|---|---|---|---|
| 阶段1 | A-D → 进入 E | SSOT 4 份引用链完成 + `@requirement_score>=9` | 补齐 SSOT、评分达标 |
| 阶段2 | E-F | 可选实现模块台账启用并推进到完成 | `ui/*`、`frontend/static`、`backend/implementation` |
| 阶段3 | G-H | 对接（FULLSTACK）+ 按 intent 的最终验收台账完成 | `integration/fe-be`、`test/*-acceptance` |
| 阶段4（可选） | H | `meta/final-review` 启用并完成 | `meta/final-review` |

补充：`test/frontend-acceptance` / `test/backend-acceptance` 属于阶段3“测试验收”范畴，但允许在 Phase F/G 提前启用与执行（不依赖联调）。

硬门禁：进入阶段 E+ 前，`@requirement_score` 必须 >=9。

阶段4（用户视图，可选）：当阶段3（测试验收）完成后，可显式启用 `meta/final-review` 生成“总验收审查”台账；默认不生成。

## 4.4 模块中文名对照（v1）

- `data/schema-baseline`：需求范围数据模型与 Schema 基线
- `data/interaction-model`：数据交互业务模型
- `ui/prototype`：UI 原型（独立原型）
- `ui/frontend-prototype`：UI 原型（前端即原型）
- `frontend/static`：前端实现（静态页/交互壳层）
- `backend/implementation`：后端实现
- `integration/fe-be`：前后端对接（契约/交付物/对齐任务）
- `test/frontend-acceptance`：前端测试验收
- `test/backend-acceptance`：后端测试验收
- `test/integration-acceptance`：联调测试验收
- `meta/final-review`：总验收审查（可选，显式要求才生成）

## 4.5 `@integration_profile`（二期：对接包分级，仅 `integration/fe-be` 生效）

- 取值：`MINIMAL_REQUIRED | STANDARD`
- 默认值（新建 FULLSTACK 方案包）：`MINIMAL_REQUIRED`
- 存量兼容：旧包缺失该字段时，视为 `STANDARD`（不改变历史行为）。
- 作用范围：仅影响对接模块的“模板选择与任务/文档粒度”，不改变 Phase G/H 门禁语义与模块依赖链。
- 输出路径不分叉：仍固定落盘到 `tracks/integration/fe-be-contract.md`、`outputs/integration/fe-be-handoff.md`、`ledgers/integration/fe-be/ledger.csv`、`outputs/tasks/integration/fe-be-task.md`。

## 4.6 `@plan_topology`（二期：方案包拓扑，可选）

- 取值：`FLAT | TREE`
- 默认值：`FLAT`（保持当前模块级扁平结构）。
- `TREE` 语义：仅增强任务组织（父子层级）与渲染视图；不新增破坏性列，仍以 `ledgers/**/ledger.csv` 为状态主源。
- 校验建议：当启用 `TREE` 时，应在 `validate_package.py` 中增加层级编码与父子完整性校验；未启用时不得新增硬失败项（避免误伤旧包）。
- 二期产物：`outputs/plan-tree.html`（纯离线，可搜索/折叠；`FLAT`=模块→任务平铺；`TREE`=按 `task_node_id` 的 `.` 层级渲染；由 `harden_package.py` 刷新）。
- 三期增强：当启用 `TREE` 且存在深度 >=3 的 `task_node_id`（如 `A.1.1`）时，`validate_package.py` 会校验 `upstream_freeze_refs` 是否包含带 `#锚点` 的引用（默认 warning；`--require-finalized` 下升级为 error）；`harden_package.py` 会在 `outputs/task.md` 自动区块中输出“模块冻结联动摘要”，用于检查“任务细化但冻结未细化”的漂移风险。

## 4.7 `@package_size_mode`（二期：小方案包模式，可选）

- 取值：`DEFAULT | SMALL`
- 默认值：`DEFAULT`
- 语义：`SMALL` 仅影响“细拆建议/交互提示策略”，不改变阶段门禁与模块依赖链；真正的任务粒度仍以 ledger 与 `@plan_topology` 为准。

## 4.8 子方案包（可多级，增强）

- 创建入口：`create_subpackage.py`（默认 dry-run；`--apply --yes` 才写入）
- 子包 `manifest.md` 需包含：`@package_kind=CHILD`、`@parent_package`、`@parent_task_node_id`、`@parent_ledger_id`、`@parent_freeze_sha256`（冻结 hash）
- 父包回链：父节点行 `deliverable_refs` 追加 `ha_child_package:v1=<relative_child_package_path>`
- 子包 SSOT 继承锚点：`tracks/product/requirement-source.md` 内 `HA_PARENT_REF` 区块（由模板 `helloagents-templates/tracks-product-parent-ref-block-template.md` 驱动）
- 校验门禁：`validate_package.py` 默认 warning；`--require-executable/--require-finalized` 会升级为 error（含双向一致性、漂移检测与父级完成聚合）

## 5. 写入边界（write_scope）

- 台账必须包含 `write_scope`，并通过 `validate_package.py` 校验其互斥性与合法性。
- 语法与判重规则见：`references/write-scope.md`。

## 5.1 Schema 增量门禁

- 当 `tracks/data/schema-baseline.md` 的“增量设计”声明了新增/变更字段时，必须同步提供 `tracks/data/schema-migration.sql`，且 DDL 至少覆盖所有声明字段名。
- 当需求不涉及库结构变更时，`tracks/data/schema-migration.sql` 需显式标记 `NO_SCHEMA_CHANGE=YES`，避免“遗漏 SQL 增量脚本”被静默放过。
- 验收强门禁（`validate_package.py --require-finalized`）下，默认会自动发现项目内 Schema 真相源 SQL 文件，并校验增量字段/表是否已同步。
- 若 `manifest.md` 配置 `@schema_truth_source=<相对项目根路径>`，则按该文件强制校验；若不适用可设为 `NONE/SKIP`（跳过该校验）。

## 5.2 知识库同步门禁（按模块）

- 验收强门禁（`validate_package.py --require-finalized`）下，会按“已完成模块台账”触发知识库回链校验（模块内全部任务 `DONE/SKIPPED` 且至少 1 条 `DONE` 视为已完成）。
- 触发域映射：
  - `backend/implementation` → `backend`
  - `frontend/static` / `ui/*` → `frontend`
  - `integration/fe-be` → `integration`
  - `test/*-acceptance` → `test`
  - `data/*` → `data`
- 默认模式：`@kb_sync_mode=AUTO`，自动发现 `helloagents/wiki/*`、`helloagents/wiki/modules/*`、`helloagents/wiki/memories/index.md` 等候选文件并校验回链。
- 显式配置：可用 `@kb_sync_backend_paths`、`@kb_sync_frontend_paths`、`@kb_sync_integration_paths`、`@kb_sync_test_paths`、`@kb_sync_data_paths` 指定文件（相对项目根，`|` 分隔）。
- 关闭策略：`@kb_sync_mode=NONE/SKIP` 关闭全局；或把某个 `@kb_sync_*_paths` 设为 `NONE/SKIP` 仅关闭该域。
- 回链判定：候选文件需至少出现当前方案包引用（`helloagents/plan/<package>/`、归档路径，或 `<package_name>`）。

## 6. 模块分片与台账映射（v1）

每个启用模块都必须满足：

- 1 本台账：`ledgers/<lane>/<module>/ledger.csv`
- 1 份模块分片：`outputs/tasks/<lane>/<module>-task.md`

当 `@execution_master=LEDGER_MASTER` 时，`ledgers/**/ledger.csv` 为任务与状态主源；模块分片作为人类阅读视图，由 `scripts/harden_package.py` 自动注入稳定主键与写入边界（见 `references/state.md`）。
