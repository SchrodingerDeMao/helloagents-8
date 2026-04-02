# 方案包清单: demo-status-sync

> **@plan_version:** v2
> **@pkg_type:** implementation
> **@complexity_initial:** UNKNOWN（未评估/待复核）
> **@complexity_review:** UNKNOWN（未评估/待复核）
> **@delivery_mode:** NORMAL（普通交付（必须同步知识库））
> **@task_release_gate_granularity:** GROUPED（按分组生成门禁任务）
> **@audience_scope:** UNKNOWN（待判定/需在 evaluate 或 design 阶段收口）
> **@user_input_contract_gate:** ENABLED（启用终端用户可见面契约门禁，历史字段名保留）
> **@progressive_disclosure:** ENABLED（启用渐进式披露与接口级冻结）
> **@granularity_level:** L0（仅冻结功能骨架）
> **@task_api_granularity:** INTERFACE（按接口拆分任务）
> **@field_freeze_mode:** REQUEST_RESPONSE（同时冻结请求与响应字段）
> **@score_refine_mode:** ENABLED（评分输出可执行补齐清单）
> **@parallel_unit:** INTERFACE（按接口并行）
> **@parallel_ready:** FALSE（尚未满足接口级并行开发门禁）
> **@interface_id_strategy:** METHOD_PATH（按 METHOD + PATH 规范化生成 interface_id）
> **@field_id_strategy:** INTERFACE_DIRECTION_PATH（按 interface_id + direction + json_path 生成 field_id）
> **@status_sync_mode:** TASK_MASTER（默认模式：outputs/task.md 为状态主源，CSV 为受控快照）
> **@status_sync_enabled:** TRUE（显式启用 task / CSV 状态同步）
> **@status_sync_conflict_policy:** report-and-stop（先报告冲突并停止，等待主代理裁决）
> **@status_sync_backwrite_release_gate:** FALSE（默认不自动回写 release-gate）
> **@task_node_id_strategy:** TRACE_INTERFACE_NUMBER（优先基于 traceId/interface_id/引用锚点生成稳定 task_node_id）
> **@csv_row_binding_mode:** STRICT（严格要求 task_node_id 唯一映射）
> **@acceptance_mode:** STANDARD（标准模式：跨角色 UAT、Release Gate 与主代理收口）
> **@final_confirm:** NO（未收口定稿/禁止执行）
> **@created_at:** 2026-03-16T11:08:18
> **@generated_by:** helloagents-v8/scripts/create_package.py

## 说明
- 本文件是 `plan_v2` 的元信息入口。
- `tracks/*` 为真相源，`outputs/*` 为生成视图。
- 若要调整口径，请先修改 `tracks/*`，再执行 `harden_package.py`。
- 方案 C 采用“文档先行 + 高保真原型先放行（按需）+ 正式代码并行开发 + 主代理收口”模式。
- 反西瓜固定顺序：`Pre-mortem → DoD 冻结 → 契约/追溯矩阵 → 跨角色 UAT → Release Gate → Blameless Postmortem`。
- 每个功能点必须补齐 `谁发起 / 谁可见 / 谁处理 / 数据从哪来 / 证据怎么留` 五字段。
- `@task_release_gate_granularity` 用于控制 `release-gate` 在 `outputs/task.md` 的展开粒度；默认 `GROUPED`，可改为 `ITEMIZED`。
- `@progressive_disclosure` 用于启用渐进式披露；启用后方案包默认按 `traceId -> interface_id -> field_id -> evidence_id` 四层回链建模。
- `@granularity_level` 用于声明当前冻结深度：`L0` 功能骨架、`L1` 接口注册、`L2` 字段契约、`L3` 证据与放行冻结。
- `@task_api_granularity` 用于控制任务拆分粒度：`FEATURE` 保持旧功能点粒度，`INTERFACE` 启用“单接口单任务”。
- `@field_freeze_mode` 用于声明字段冻结范围；默认 `REQUEST_RESPONSE`，要求请求/响应字段均可追溯。
- `@score_refine_mode` 用于声明评分是否输出可执行补齐清单；默认 `ENABLED`。
- `@parallel_unit` 用于声明并行开发最小单元；默认 `INTERFACE`。
- `@parallel_ready` 仅在全部变更接口满足并行门禁时才允许切为 `TRUE`。
- `@status_sync_mode` / `@status_sync_enabled` / `@status_sync_conflict_policy` 用于声明 task 与 CSV 的状态主源模式；新包默认 `TASK_MASTER + FALSE + report-and-stop`。
- `@status_sync_backwrite_release_gate` 默认为 `FALSE`；当前该字段仅用于声明/预留回写策略，即使设为 `TRUE`，现阶段也不启用真实 `release-gate` 写回；真实能力仍以同步脚本为准。
- `@task_node_id_strategy` / `@csv_row_binding_mode` 用于声明 `task_node_id` 生成策略与 CSV 绑定严格度；默认 `TRACE_INTERFACE_NUMBER + STRICT`。
- 受众判定：`@audience_scope` 用于声明当前方案包主受众：`END_USER / TECHNICAL / MIXED / UNKNOWN`；`UNKNOWN` 仅允许在澄清阶段短暂存在，不得带入 finalized。
- 渐进门禁：`@user_input_contract_gate` 是历史字段名，当前用于控制“终端用户可见面契约”门禁；新建方案包默认 `ENABLED`，老方案包如需启用可在 manifest 中手工补上。
- 可选元信息：`@acceptance_mode` 用于控制阶段 D 的验收口径；默认 `STANDARD`，仅当需求用户显式选择 `CODE_QUALITY_ONLY` 时，才启用“代码质量验收放行 / 延后线上联调”模式。

## 渐进式披露规则
- `L0`：允许仅冻结功能点、入口、角色、动作与 owner，不要求真实接口字段齐全。
- `L1`：要求所有变更接口补齐 `interface_id / method / path / owner / consumer`。
- `L2`：要求所有变更接口补齐请求字段冻结表与响应字段冻结表，且不再保留 `[待补充]`。
- `L3`：要求测试、证据、release-gate 与回滚链路可回填，且 `parallel_ready`、`evidence_id` 与 `case_id` 可追溯。

## 目录索引
- tracks/
  - product/prd.md
  - product/business-flow.mmd
  - ux/interaction-flow.mmd
  - frontend/implementation-and-interaction.md
  - backend/api-spec.md
  - integration/fe-be-contract.md
  - ui/prototype-spec.md
  - ui/prototype-delivery.md
  - test/test-cases.md
  - test/test-procedure.md
  - implementation/write-packets.md
  - implementation/execution-packets/backend.md
  - implementation/execution-packets/frontend.md
  - implementation/execution-packets/prototype-frontend.md
  - implementation/execution-packets/default.md
  - implementation/owner-matrix.md
  - acceptance/release-gate.md
- deliverables/
  - prototype/（按需创建：原型工程与导出目录）
- outputs/
  - why.md
  - how.md
  - task.md
