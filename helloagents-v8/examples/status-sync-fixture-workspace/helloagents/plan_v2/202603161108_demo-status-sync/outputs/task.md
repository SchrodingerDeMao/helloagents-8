# 视图-任务清单: demo-status-sync

> **@pkg_type:** implementation
> **@complexity_initial:** UNKNOWN（未评估/待复核）
> **@complexity_review:** UNKNOWN（未评估/待复核）
> **@delivery_mode:** NORMAL（普通交付（必须同步知识库））
> **@acceptance_mode:** STANDARD（标准模式：跨角色 UAT、Release Gate 与主代理收口）
> **@task_api_granularity:** INTERFACE（按接口拆分任务）
> **@granularity_level:** L0（仅冻结功能骨架）
> **@parallel_ready:** FALSE（尚未满足接口级并行开发门禁）
> **@final_confirm:** NO（未收口定稿/禁止执行）
> **@plan_version:** v2

## 1. 阶段 A：需求澄清、文档先行与方案冻结

### 1.1 冻结 Pre-mortem 与功能点闭环目标
<!-- HA_TASK_NODE_ID: tn-tracks-product-prd-md-pre-mortem-预演失败-c24d0970912a -->
- [√] 冻结 `prd / business-flow / interaction-flow`，明确失败场景、触发信号、预防动作与功能点五字段目标卡。
Refs:
- @track: tracks/product/prd.md#Pre-mortem（预演失败）
- @track: tracks/product/prd.md#功能点闭环卡片（五字段）
- @track: tracks/product/business-flow.mmd
- @track: tracks/ux/interaction-flow.mmd

### 1.2 冻结研发契约与追溯矩阵
<!-- HA_TASK_NODE_ID: tn-tracks-frontend-implementation-and-interaction-m-be1434e9dbee -->
- [X] 冻结 `frontend / backend / fe-be-contract / document-link-matrix(按需)`，明确逐功能接口/字段/交互/测试矩阵、功能点五字段闭环卡与追溯矩阵，并确认对接文档已显式引用前端/后端研发文档。
Refs:
- @track: tracks/frontend/implementation-and-interaction.md#逐功能交互矩阵（开工必备）
- @track: tracks/frontend/implementation-and-interaction.md#功能点闭环卡对齐
- @track: tracks/backend/api-spec.md#逐功能接口/字段矩阵（开工必备）
- @track: tracks/backend/api-spec.md#功能点闭环卡对齐
- @track: tracks/integration/fe-be-contract.md#逐功能接口/字段/交互/测试总矩阵（开工必备）
- @track: tracks/integration/fe-be-contract.md#功能点五字段闭环卡（强制）
- @track: tracks/integration/fe-be-contract.md#需求 / 契约 / 测试 / 证据追溯矩阵

### 1.3 冻结 DoD、测试文档与 Release Gate / 主代理收口门禁
<!-- HA_TASK_NODE_ID: tn-tracks-implementation-execution-packets-backend-a4c8a4f0583c -->
- [ ] 冻结 `execution-packets / test-cases / test-procedure / release-gate`，明确 DoD、跨角色 UAT、Release Gate 与 Postmortem 触发规则。
Refs:
- @track: tracks/implementation/execution-packets/backend.md#功能点 DoD 冻结（强制）
- @track: tracks/test/test-cases.md#功能点五字段核验用例
- @track: tracks/test/test-procedure.md#跨角色 UAT 执行步骤
- @track: tracks/acceptance/release-gate.md#Pre-mortem 门禁
- @track: tracks/acceptance/release-gate.md#Release Gate 放行门禁

## 2. 阶段 B：正式并行开发

### 2.1 冻结正式研发契约与执行门禁
<!-- HA_TASK_NODE_ID: tn-tracks-product-prd-md-目标与范围-b67d7b12ed73 -->
- [ ] 以已冻结的产品、研发、测试与验收文档为真相源，确认 `fe-be-contract / owner-matrix / 接口级矩阵（若存在） / execution-packets / test / release-gate` 已收口，再执行 `harden_package.py` + `validate_package.py`；`--require-finalized` 留给最终交付前执行。
Refs:
- @track: tracks/product/prd.md#目标与范围
- @track: tracks/frontend/implementation-and-interaction.md#逐功能交互矩阵（开工必备）
- @track: tracks/backend/api-spec.md#逐功能接口/字段矩阵（开工必备）
- @track: tracks/integration/fe-be-contract.md#逐功能接口/字段/交互/测试总矩阵（开工必备）
- @track: tracks/test/test-cases.md#逐功能测试矩阵（开工必备）
- @track: tracks/integration/fe-be-contract.md#冻结结论
- @track: tracks/implementation/owner-matrix.md#Track: 文件所有权矩阵
- @track: tracks/implementation/execution-packets/backend.md#执行包列表
- @track: tracks/implementation/execution-packets/frontend.md#执行包列表
- @track: tracks/implementation/execution-packets/default.md#执行包列表
- @track: tracks/acceptance/release-gate.md#DoD 冻结门禁
- @track: tracks/acceptance/release-gate.md#契约 / 追溯矩阵门禁

### 2.2 正式后端开发
<!-- HA_TASK_NODE_ID: tn-tracks-backend-api-spec-md-接口级功能点任务矩阵-单接口单任务-强制-6c83a9d65004 -->
- [ ] 按冻结后的后端接口文档、前后端对接文档与接口级任务矩阵实现正式后端改动。
Refs:
- @track: tracks/backend/api-spec.md#接口级功能点任务矩阵（单接口单任务，强制）
- @track: tracks/integration/fe-be-contract.md#接口级四链路矩阵（traceId -> interfaceId -> caseId -> evidenceId）
- @track: tracks/implementation/owner-matrix.md#Track: 文件所有权矩阵

### 2.2.1 `TASK-DEMO-001` `IF-DEMO-001` POST /api/demo/status-sync
<!-- HA_TASK_NODE_ID: tn-待补充-ac6b67225956 -->
- [ ] 覆盖功能点：TRACE-DEMO-001
- [ ] 后端实现：`POST` `/api/demo/status-sync`
- [ ] 鉴权与权限：loginRequired
- [ ] 幂等/并发约束：request_id 幂等
- [ ] 用例绑定：CASE-DEMO-001
- [ ] 证据归档：EVID-DEMO-001
- [ ] 放行门禁：tracks/acceptance/release-gate.md#Release Gate 放行门禁
Refs:
- @track: tracks/backend/api-spec.md#接口级功能点任务矩阵（单接口单任务，强制）
- @track: tracks/integration/fe-be-contract.md#接口级四链路矩阵（traceId -> interfaceId -> caseId -> evidenceId）

### 2.3 正式前端开发
<!-- HA_TASK_NODE_ID: tn-tracks-frontend-implementation-and-interaction-m-94dbd33fb1f8 -->
- [ ] 以后端契约、前端实现文档与接口级联调任务矩阵为真相源推进正式前端；未冻结接口不得跳过契约直接实现。
Refs:
- @track: tracks/frontend/implementation-and-interaction.md#接口级前端联调任务矩阵（用于任务细分）
- @track: tracks/integration/fe-be-contract.md#接口级四链路矩阵（traceId -> interfaceId -> caseId -> evidenceId）
- @track: tracks/implementation/owner-matrix.md#Track: 文件所有权矩阵

### 2.3.1 `TASK-DEMO-001` `IF-DEMO-001` 状态同步演示页
<!-- HA_TASK_NODE_ID: tn-待补充-5a952940a66a -->
- [ ] 覆盖功能点：TRACE-DEMO-001
- [ ] 前端模块：状态同步演示页
- [ ] 联调动作：点击“同步状态”按钮并刷新结果区域
- [ ] 用例绑定：CASE-DEMO-001
- [ ] 证据归档：EVID-DEMO-001
- [ ] 放行门禁：tracks/acceptance/release-gate.md#Release Gate 放行门禁
Refs:
- @track: tracks/frontend/implementation-and-interaction.md#接口级前端联调任务矩阵（用于任务细分）
- @track: tracks/integration/fe-be-contract.md#接口级四链路矩阵（traceId -> interfaceId -> caseId -> evidenceId）

## 3. 阶段 C：跨角色 UAT、Release Gate 与主代理收口

### 3.1 跨角色 UAT → Release Gate → Blameless Postmortem
<!-- HA_TASK_NODE_ID: tn-tracks-integration-fe-be-contract-md-逐功能接口-字段-交互-a314f27143d1 -->
- [ ] 先完成跨角色 UAT 与证据留存，再完成 Release Gate 放行裁决；若命中阻断或事故阈值，继续补 Blameless Postmortem 与改进行动。
Refs:
- @track: tracks/integration/fe-be-contract.md#逐功能接口/字段/交互/测试总矩阵（开工必备）
- @track: tracks/backend/api-spec.md#逐功能接口/字段矩阵（开工必备）
- @track: tracks/frontend/implementation-and-interaction.md#逐功能交互矩阵（开工必备）
- @track: tracks/test/test-cases.md#逐功能测试矩阵（开工必备）
- @track: tracks/test/test-cases.md#功能点五字段核验用例
- @track: tracks/test/test-cases.md#跨角色 UAT 用例（强制）
- @track: tracks/test/test-procedure.md#跨角色 UAT 执行步骤
- @track: tracks/acceptance/release-gate.md#Pre-mortem 门禁
- @track: tracks/acceptance/release-gate.md#Release Gate 放行门禁
- @track: tracks/acceptance/release-gate.md#复盘门禁（Blameless Postmortem）

### 3.1.1 Release Gate 与主代理收口门禁细项（来自 `release-gate`）
<!-- HA_TASK_NODE_ID: tn-release-gate-9b1c27a55eea -->

### 3.1.1.1 Pre-mortem 门禁
<!-- HA_TASK_NODE_ID: tn-pre-mortem-门禁-ec89785b844e -->
- [ ] 已冻结失败场景、触发信号、预防动作与回滚入口

### 3.1.1.2 DoD 冻结门禁
<!-- HA_TASK_NODE_ID: tn-dod-冻结门禁-bc16b107be04 -->
- [ ] `execution-packets` 的 DoD、证据、禁止改动范围已冻结

### 3.1.1.3 契约 / 追溯矩阵门禁
<!-- HA_TASK_NODE_ID: tn-契约-追溯矩阵门禁-da7019386f3d -->
- [ ] `prd / frontend / backend / integration / test` 的追溯矩阵已闭环
- [ ] `manifest` 已冻结 `@progressive_disclosure / @granularity_level / @task_api_granularity / @field_freeze_mode`
- [ ] `backend / frontend / integration` 三处接口级矩阵已对齐 `task_id + interface_id`

### 3.1.1.4 跨角色 UAT 门禁
<!-- HA_TASK_NODE_ID: tn-跨角色-uat-门禁-efadcf40ff06 -->
- [ ] 关键角色的端到端链路已具备执行与回填入口

### 3.1.1.5 Release Gate 放行门禁
<!-- HA_TASK_NODE_ID: tn-release-gate-放行门禁-263153036ff4 -->
- [ ] `interface_registry_coverage`：每个变更接口均存在唯一 `interface_id`
- [ ] `field_registry_coverage`：每个变更接口均存在请求/响应字段冻结记录
- [ ] `task_node_coverage`：`outputs/task.md / execution-packets / integration / test-cases` 均可回链到同一 `interface_id`
- [ ] `parallel_ready_coverage`：仅当全部变更接口达到 `L2` 才允许 `@parallel_ready=TRUE`

### 3.1.1.6 接口与知识库门禁
<!-- HA_TASK_NODE_ID: tn-接口与知识库门禁-0c5d40be7ee1 -->
- [ ] 原型评审结论、接口冒烟记录、联调回归结果、备份恢复记录已完成归档

### 3.1.1.7 放行结论（必填）
<!-- HA_TASK_NODE_ID: tn-放行结论-必填-d6e60f93e95f -->
- [ ] 放行结论、风险残留、回滚说明已明确并可追溯

### 3.1.1.8 复盘门禁（Blameless Postmortem）
<!-- HA_TASK_NODE_ID: tn-复盘门禁-blameless-postmortem-4b72f64028be -->
- [ ] 若命中事故/阻断阈值，已完成无责复盘并回填改进行动
