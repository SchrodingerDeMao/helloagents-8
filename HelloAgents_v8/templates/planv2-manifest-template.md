# 方案包清单: [功能名称]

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
[状态同步模式说明]
[release-gate回写说明]
[task节点绑定说明]
- [执行口径真相源]
- 受众判定：`@audience_scope` 用于声明当前方案包主受众：`END_USER / TECHNICAL / MIXED / UNKNOWN`；`UNKNOWN` 仅允许在澄清阶段短暂存在，不得带入 finalized。
- 渐进门禁：`@user_input_contract_gate` 是历史字段名，当前用于控制“终端用户可见面契约”门禁；新建方案包默认 `ENABLED`，老方案包如需启用可在 manifest 中手工补上。
[验收模式说明]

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
