# Track: 执行任务索引

## 说明
- 本文件作为 `execution-packets/` 目录的总索引、编排说明与子任务导航页。
- `harden_package.py` 在兼容模式下会从 `tracks/implementation/execution-packets/*.md` 拆分正式执行任务；接口模式下则优先读取 backend / frontend / integration 的接口级矩阵，仅在接口矩阵无有效行时回退到 execution-packets。
- 当 `@task_api_granularity=INTERFACE` 时，`harden_package.py` 会优先读取 `backend / frontend / integration` 的接口级矩阵，再回退到 execution-packets。
- 稳定真相源：新模式优先 `task_id + interface_id`，旧模式兼容 `packet_id + 子任务标题`。

## 子任务回链约定
- 后端：优先读取 `tracks/backend/api-spec.md#接口级功能点任务矩阵（单接口单任务，强制）`。
- 前端：优先读取 `tracks/frontend/implementation-and-interaction.md#接口级前端联调任务矩阵（用于任务细分）`。
- 对接：`tracks/integration/fe-be-contract.md#接口级四链路矩阵（traceId -> interfaceId -> caseId -> evidenceId）` 作为接口级 SSOT。
- 旧 execution-packets 仍可作为兼容输入源，用于未启用接口级粒度的历史方案包。

## 自动生成的任务回链索引
- 本节由 `harden_package.py` 自动维护，记录 `outputs/task.md` 与 execution packet / interface matrix 子任务的稳定回链。
<!-- HA_AUTO:BEGIN write-packet-task-index:v1 -->
- 本节由 `harden_package.py` 自动维护，禁止手工修改 `HA_AUTO` 块内容。
- 续接新会话时：先定位 `task_id`，再按 `track_path + source_section` 回到接口矩阵或 execution-packets 真相源。

- 当前共生成 `2` 条回链记录（含接口级任务、执行包节点与展开子任务）。

| row_type | task_id | task_node_id | owner | packet_id | task_title | track_path | source_section |
| --- | --- | --- | --- | --- | --- | --- | --- |
| interface | 2.2.1 | tn-待补充-ac6b67225956 | backend | TASK-DEMO-001 | `TASK-DEMO-001` `IF-DEMO-001` POST /api/demo/status-sync | tracks/backend/api-spec.md | 接口级功能点任务矩阵（单接口单任务，强制） |
| interface | 2.3.1 | tn-待补充-5a952940a66a | frontend | TASK-DEMO-001 | `TASK-DEMO-001` `IF-DEMO-001` 状态同步演示页 | tracks/frontend/implementation-and-interaction.md | 接口级前端联调任务矩阵（用于任务细分） |
<!-- HA_AUTO:END write-packet-task-index:v1 -->

## 目录
- `tracks/implementation/execution-packets/backend.md`
- `tracks/implementation/execution-packets/frontend.md`
- `tracks/implementation/execution-packets/prototype-frontend.md`
- `tracks/implementation/execution-packets/default.md`
