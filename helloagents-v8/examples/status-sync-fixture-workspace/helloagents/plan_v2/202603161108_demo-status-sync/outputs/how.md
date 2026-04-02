# 视图-技术设计: demo-status-sync

> **@pkg_type:** implementation
> **@complexity_initial:** UNKNOWN（未评估/待复核）
> **@complexity_review:** UNKNOWN（未评估/待复核）
> **@delivery_mode:** NORMAL（普通交付（必须同步知识库））
> **@final_confirm:** NO（未收口定稿/禁止执行）
> **@plan_version:** v2

## 说明
- 本文件为 tracks 的链接视图，主代理负责收口后统一 harden。

## 口径与证据
- `[tracks/product/prd.md](../tracks/product/prd.md)`
- `[tracks/product/business-flow.mmd](../tracks/product/business-flow.mmd)`
- `[tracks/ux/interaction-flow.mmd](../tracks/ux/interaction-flow.mmd)`
- `[tracks/frontend/implementation-and-interaction.md](../tracks/frontend/implementation-and-interaction.md)`
- `[tracks/backend/api-spec.md](../tracks/backend/api-spec.md)`
- `[tracks/integration/fe-be-contract.md](../tracks/integration/fe-be-contract.md)`
- `[tracks/ui/prototype-spec.md](../tracks/ui/prototype-spec.md)`
- `[tracks/ui/prototype-delivery.md](../tracks/ui/prototype-delivery.md)`
- `[tracks/test/test-cases.md](../tracks/test/test-cases.md)`
- `[tracks/test/test-procedure.md](../tracks/test/test-procedure.md)`
- `[tracks/implementation/write-packets.md](../tracks/implementation/write-packets.md)`
- `[tracks/implementation/execution-packets/backend.md](../tracks/implementation/execution-packets/backend.md)`
- `[tracks/implementation/execution-packets/frontend.md](../tracks/implementation/execution-packets/frontend.md)`
- `[tracks/implementation/execution-packets/prototype-frontend.md](../tracks/implementation/execution-packets/prototype-frontend.md)`
- `[tracks/implementation/execution-packets/default.md](../tracks/implementation/execution-packets/default.md)`
- `[tracks/implementation/owner-matrix.md](../tracks/implementation/owner-matrix.md)`
- `[tracks/acceptance/release-gate.md](../tracks/acceptance/release-gate.md)`

## 链接索引
- `tracks/*` 为真相源；`outputs/why.md` 与 `outputs/how.md` 为只读链接视图。
- `outputs/task.md` 的结构、编号与 Refs 由 `harden_package.py` 维护；checkbox 执行状态允许主代理按真实进度回写。
- 重新执行 `harden_package.py` 时，会按 `task_id + checklist 文本` 尽量保留已有 checkbox 状态。
- 如需调整事实性口径，先修改 `tracks/*`，再重新执行 `harden_package.py`。
