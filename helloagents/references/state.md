# 状态与执行口径（HelloAgents v9）

> 本文件用于定义 v9 的“执行状态主源、台账字段、同步约定”。与旧版不兼容。

## 1. 执行主源模式

- `LEDGER_MASTER`（默认，当前唯一支持）：`ledgers/**/ledger.csv` 为状态主源；`outputs/task.md` 为人类总览视图（由脚本生成/刷新）

> v9 默认不使用“子代理并行”；并行靠多会话分别认领 ledger。
>
> 说明：`TASK_MASTER` 为预留语义（未实现）；当前版本会对非 `LEDGER_MASTER` 的 `@execution_master` 直接 hard fail，避免误用与口径误解。

## 2. manifest 元信息（v9）

必须存在于 `manifest.md`：

- `@delivery_intent: FULLSTACK | FRONTEND_ONLY | BACKEND_ONLY`
- `@prototype_mode: SEPARATE | FRONTEND_AS_PROTOTYPE | SKIP`
- `@phase: A | B | C | D | E | F | G | H`
- `@requirement_score: 0-10`（进入阶段 E+ 的硬门禁：必须 >=9；A-D 可先填 0）
- `@enabled_task_modules: auto | <comma-separated>`
- `@execution_master: LEDGER_MASTER`

建议存在（可选）：

- `@created_at: YYYY-MM-DDTHH:mm:ssZ`
- `@ssot_version: 1`
- `@frontend_stack: AUTO | VUE | UNKNOWN`
- `@backend_stack: AUTO | JAVA | UNKNOWN`
- `@integration_profile: MINIMAL_REQUIRED | STANDARD`（二期：仅对接模块 `integration/fe-be` 生效；FULLSTACK 新建包默认 MINIMAL_REQUIRED；存量缺省视为 STANDARD）
- `@plan_topology: FLAT | TREE`（二期：方案包拓扑；默认 FLAT；TREE 仅增强任务组织与渲染）
- `@package_size_mode: DEFAULT | SMALL`（二期：仅影响“细拆建议/提示策略”，不改变阶段门禁与模块依赖链）
- `@package_kind: MAIN | CHILD`（增强：子方案包（可多级）；默认 MAIN；CHILD 表示该包需回链父包并启用漂移检测；CHILD 包仍可继续生成 CHILD，从而形成多级包树）
- `@parent_package: NONE | <relative_path>`（增强：仅当 `package_kind=CHILD` 使用；父包路径需相对 `<project-root>`）
- `@parent_task_node_id: NONE | <task_node_id>`（增强：仅当 `package_kind=CHILD` 使用；父包内被外提/拆分的父节点主键）
- `@parent_ledger_id: NONE | <ledger_id>`（增强：仅当 `package_kind=CHILD` 使用；父节点所在台账 id，如 `integration/fe-be`）
- `@parent_freeze_at: NONE | <UTC_ISO>`（增强：父包 SSOT 冻结时间；用于漂移检测）
- `@parent_freeze_sha256: NONE | <sha256_hex>`（增强：父包 SSOT bundle 的 sha256；用于漂移检测；算法见二期文档第 16 节）
- `@schema_truth_source: AUTO | <relative_path> | NONE | SKIP`（Schema 真相源；详见 `references/package.md`）
- `@kb_sync_mode: AUTO | NONE | SKIP`（知识库同步回链；详见 `references/package.md`）
- `@kb_sync_backend_paths: AUTO | <relative_path>|... | NONE | SKIP`（相对项目根路径，`|` 分隔）
- `@kb_sync_frontend_paths: AUTO | <relative_path>|... | NONE | SKIP`（相对项目根路径，`|` 分隔）
- `@kb_sync_integration_paths: AUTO | <relative_path>|... | NONE | SKIP`（相对项目根路径，`|` 分隔）
- `@kb_sync_test_paths: AUTO | <relative_path>|... | NONE | SKIP`（相对项目根路径，`|` 分隔）
- `@kb_sync_data_paths: AUTO | <relative_path>|... | NONE | SKIP`（相对项目根路径，`|` 分隔）

> 说明：为避免口径漂移，本章节字段清单必须与 `helloagents-templates/manifest-template.md` 保持一致。

> 约束（v1）：`enabled_task_modules` 若为显式列表，仍必须与 `delivery_intent/prototype_mode` 一致；且 `integration/fe-be` 必须同时启用 `frontend/static + backend/implementation`，对应测试模块也必须满足依赖（由 `validate_package.py` hard fail）。

补充（v9.2）：阶段化门禁中，允许在阶段 F/G 提前启用单端验收模块：

- `test/frontend-acceptance`
- `test/backend-acceptance`

阶段 H 仍表示“最终验收阶段”，会按 `delivery_intent` 自动启用对应的最终验收模块（FULLSTACK=联调验收）。

补充（v9.1）：阶段4（用户视图，可选）使用模块 `meta/final-review`（总验收审查）。约束：

- 仅允许在 `@phase=H` 启用
- 必须先启用并完成对应 `test/*` 验收台账（否则 `advance_phase.py` 会阻断）

## 3. 台账（ledger.csv）最低字段集（v1）

每本 `ledgers/**/ledger.csv` 必须包含以下列（列名固定）：

- `task_node_id`：稳定主键（跨 outputs/tasks 与 ledger 对齐）
- `ledger_id`：台账标识（建议与目录一致，如 `data/interaction-model`）
- `lane`：执行泳道（如 `data` / `frontend` / `backend` / `integration` / `test` / `meta`）
- `task_id`：台账内任务编号（建议 `L001`、`L002`...）
- `traceId`：追溯 id（从 SSOT/契约矩阵映射；无则填 `[?]`）
  - 推荐格式：`REQ-001|CASE-003`（用 `|` 分隔多个 token；token 允许混排）
  - 需求映射：当启用需求覆盖（coverage）统计时，仅识别其中的 `REQ-*` token；不要求每条 traceId 必须包含 `REQ-*`（例如纯整理/纯回归/纯架构任务）
  - 可读性建议：token 两侧不要留空格；不允许空 token（`||` 或首尾 `|`）；不建议重复 token；推荐统一大写
  - 校验强度：
    - 当前强门禁：`validate_package.py --require-finalized` 下，DONE 行 `traceId` 不得为占位符
    - 三期补充：增加“语法与可读性”校验（空 token/首尾空格/重复 token 等），默认 warning（不改变旧包兼容）
- `depends_on_ledgers`：依赖台账（用 `|` 分隔，如 `data/schema-baseline|data/interaction-model`）
- `upstream_freeze_refs`：上游冻结引用（用 `|` 分隔路径，如 `tracks/data/schema-baseline.md|tracks/data/interaction-model.md`）
- `write_scope`：写入边界（见 `references/write-scope.md`）
- `deliverable_refs`：交付物引用（用 `|` 分隔路径或说明）
- `evidence_id`：证据锚点（无则 `[?]`）
- `state`：执行状态（`TODO | DOING | DONE | BLOCKED | SKIPPED`）
- `notes`：任务描述/备注（建议写“短任务名”；禁止敏感信息）

> 说明：v1 选择用 `|` 统一承载“多值字段”，避免 CSV 里出现逗号导致必须手工加引号，降低编辑出错率。
>
> TREE 深层联动（三期）：当 `@plan_topology=TREE` 且 `task_node_id` 深度 >=3（如 `A.1.1`）时，建议 `upstream_freeze_refs` 至少包含 1 个带 `#锚点` 的引用（如 `tracks/data/interaction-model.md#子模块-...`）；`validate_package.py` 默认 warning，`--require-finalized` 下升级为 error。

## 4. 互斥写入规则（强制）

- 一个会话一次只认领 1 本台账作为主源回写。
- 任意两本可执行台账的 `write_scope` 必须互斥（同项或前缀包含均 hard fail）。
- `manifest.md` / `outputs/task.md` / `tracks/acceptance/release-gate.md` / `ledgers/index.md` 默认只允许主控会话串行回写。

> v9.1 默认提供的 meta 台账：`meta/final-review`（总验收审查）。它会占用 `tracks/acceptance/release-gate.md` 作为唯一主控回写载体。

## 5. 模块任务分片的自动注入（v1）

- `deliverable_refs`：交付物引用（用 `|` 分隔路径或说明；增强：父包可用 `ha_child_package:v1=<relative_child_package_path>` 回链子方案包）

- `ledgers/**/ledger.csv` 是任务与状态主源
- `outputs/tasks/**` 是人类阅读用的模块分片视图

> 说明：v1 选择用 `|` 统一承载“多值字段”，避免 CSV 里出现逗号导致必须手工加引号，降低编辑出错率。
>
> 父子包聚合语义（增强）：当某行 `deliverable_refs` 包含 `ha_child_package:v1=...` 时，该行可视为聚合节点。默认校验给 warning；在 `validate_package.py --require-finalized` 下会强制父子状态一致（父节点 `DONE` 需要所有子包递归完成；子包全部完成后父节点应回写为 `DONE`）。

- `ledger_id` / `task_node_id` / `traceId` / `state`
- `write_scope` / `upstream_freeze_refs` / `depends_on_ledgers`

注入区块位于 `outputs/tasks/**` 内的 `<!-- HA_AUTO:BEGIN task-slice-ledger:v1 --> ... <!-- HA_AUTO:END task-slice-ledger:v1 -->`。
请勿在该区块内手工维护；如需拆分/调整任务，直接修改对应 `ledger.csv` 行并重新 harden。

## 6. REQ 草稿生成（requirements 模式）

- 定位：从 `tracks/product/prd.md`（可选合并 `--sources`）抽取候选需求条目，生成/补齐 `tracks/product/requirement-source.md` 的 `HA_REQ_LIST` 草稿；不冻结 SSOT、不回写 ledger。
- 默认 dry-run：`python "<path-to-skill>/scripts/draft_ssot.py" <package> --path "<project-root>" --target requirements`
- 无 TTY：必须显式加 `--yes`（表示“精修按推荐动作自动确认”，避免脚本卡死）。
- 写入：追加 `--apply` 才会写入（仅更新 `HA_REQ_LIST` 区块；写入前会生成 `.bak.<UTC时间戳>` 备份）；若区块缺失，需显式 `--req-init-block` 允许自动补齐后再写入。
