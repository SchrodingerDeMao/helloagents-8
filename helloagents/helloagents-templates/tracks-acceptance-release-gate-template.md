# Release Gate（放行门禁 / 反西瓜六步汇总）

> 反西瓜六步口径与 v9 落点说明见本技能 references：`anti-watermelon-6steps.md`。
>
> 重要约束（避免模块互相耦合）：
> - 本文件是“汇总裁决层”，不承载各模块的执行细节。
> - 各模块（含 `test/*-acceptance`）只在各自 ledger 内产出 `evidence_id` 与“回写片段”。主控会话复制粘贴到本文件。
> - 只有 `meta` 台账允许写本文件（见本技能 references：`write-scope.md`）。

## 1. Pre-mortem（预演失败）
- [ ] 已在 `tracks/product/prd.md#Pre-mortem（预演失败）` 冻结 ≥3 个失败场景、预防动作与触发信号。

## 2. DoD 冻结（可判定完成定义）
- [ ] 各启用模块已在对应 `outputs/tasks/**` 与 `ledgers/**/ledger.csv` 的 `notes/deliverable_refs` 冻结 DoD（只写“可验收、可回归”的判定口径）。

## 3. 契约/追溯矩阵（可回链）
- [ ] 后端：`tracks/backend/api-spec.md`（字段/状态/幂等/事务口径可回链到 SSOT）
- [ ] 前端：`tracks/frontend/implementation-and-interaction.md`（交互/字段映射/边界态口径可回链到 SSOT）
- [ ] 对接（FULLSTACK 才有）：`tracks/integration/fe-be-contract.md` + `outputs/integration/fe-be-handoff.md`
- [ ] DONE 行追溯字段非占位符：`traceId/evidence_id/deliverable_refs`（见 `validate_package.py --require-finalized`）

## 4. 跨角色 UAT / 验收执行（证据）
- [ ] 前端单端验收：`test/frontend-acceptance`（若启用）
- [ ] 后端单端验收：`test/backend-acceptance`（若启用）
- [ ] 联调/跨角色 UAT：`test/integration-acceptance`（FULLSTACK，Phase H）
- [ ] 证据要求：每个验收模块 DONE 行 `evidence_id` 必须指向可复现证据（截图/录屏/日志/请求回放/数据快照）。

## 5. Release Gate（放行裁决）

### 5.1 放行结论
- [ ] GO / NO-GO
- [ ] 风险与已知缺口（如有）
- [ ] 回滚/后置计划（仅当 NO-GO 或显式例外口径）

### 5.2 证据索引（从各验收 ledger 复制“回写片段”）
- [ ] （粘贴区）来自 `ledgers/test/*-acceptance/ledger.csv` 最后一行 `notes`

## 6. Blameless Postmortem（无责复盘，按需触发）
- [ ] 若命中 NO-GO / 回退 / 拒收 / 重大返工：创建 `helloagents/wiki/memories/**`，并在 `wiki/memories/index.md` 登记入口，同时回链到本文件（触发原因、影响面、根因、改进行动与责任人）。

