# 反西瓜六步门禁（HelloAgents v9 落点说明）

> 目标：在 **不引入 multi-agent 并行**、不破坏 v9“**按模块独立 ledger + 按模块独立验收**”与“**Phase A–H 门禁**”的前提下，落地「反西瓜六步门禁」达到同等效果（可追溯、可验收、可回归、可复盘）。

## 0. 总原则：六步是顺序，落点是分层

v9 不把六步做成一个“集中式大流程”，而拆成三层（保持模块独立性）：

1) **全局门禁层（SSOT + Pre-mortem）**：只负责冻结“为什么做/做什么/数据口径/失败预演”。  
2) **模块门禁层（每个模块 ledger + 对应验收 ledger）**：各模块独立冻结 DoD、执行与证据回链。  
3) **汇总门禁层（Release Gate + Postmortem 索引）**：只做聚合与裁决，不吞并模块独立性。

## 1. 六步定义（顺序固定）

固定顺序（团队执行顺序固定）：

1. **Pre-mortem（预演失败）**：先把“最可能失败的点”说清楚，写出预防动作与触发信号。  
2. **DoD 冻结（可判定完成定义）**：每个模块必须写出可验收的完成标准与证据类型。  
3. **契约/追溯矩阵（可回链）**：字段/状态/流程/交付物必须可追溯到 SSOT 与模块 deliverable。  
4. **跨角色 UAT（执行与回归）**：按验收模块执行步骤，产出可复现证据（evidence）。  
5. **Release Gate（放行裁决）**：只做 GO/NO-GO 裁决与风险登记，并索引证据。  
6. **Blameless Postmortem（无责复盘）**：触发时复盘根因与改进行动，并回链到 Release Gate。

## 2. v9 推荐落点映射（保持模块独立）

| 六步门禁 | v9 推荐落点 | 责任边界（不打架） | 证据最小要求 |
|---|---|---|---|
| 1. Pre-mortem | `tracks/product/prd.md#Pre-mortem` | 产品/主控会话维护；实现/测试只消费 | ≥3 个失败场景 + 预防动作 + 触发信号 |
| 2. DoD 冻结 | 各模块 `outputs/tasks/**` + `ledgers/**/ledger.csv` 的 `notes/deliverable_refs` | 模块 owner 冻结；不写 `release-gate.md` | 每模块至少 1 条可判定 DoD + 证据类型 |
| 3. 契约/追溯矩阵 | `tracks/backend/api-spec.md` / `tracks/frontend/implementation-and-interaction.md` / `tracks/integration/fe-be-contract.md` + ledger `upstream_freeze_refs` | 契约归属各自模块；主控只做入口汇总 | DONE 行可回链到具体 deliverable（文档/交付物） |
| 4. 跨角色 UAT | `test/*-acceptance` 模块 ledgers + `tracks/test/*` | 测试/联调会话执行；只输出 evidence，不写保留文件 | DONE 行 `evidence_id` 非占位符 |
| 5. Release Gate | `tracks/acceptance/release-gate.md`（汇总） | 只允许主控会话汇总写入 | GO/NO-GO + 风险 + evidence 索引 |
| 6. Postmortem | `helloagents/wiki/memories/**` + `wiki/memories/index.md` | 只在触发条件命中时写入；主控维护入口 | 触发原因 + 根因 + 改进行动 + 回链 |

> 注：v9 的“单端验收”对应第 4 步的子集；FULLSTACK 的“跨角色 UAT”建议以 `test/integration-acceptance` 为主载体。

## 3. 按 intent 选择验收模块（v9 默认机制）

以 `manifest.md` 的 `@delivery_intent` 与 Phase 门禁为准：

- `FULLSTACK`：
  - 单端验收（可选，Phase F/G 可提前启用）：`test/frontend-acceptance`、`test/backend-acceptance`
  - 联调/跨角色 UAT（Phase H）：`test/integration-acceptance`
- `FRONTEND_ONLY`：
  - 最终验收（Phase H）：`test/frontend-acceptance`
- `BACKEND_ONLY`：
  - 最终验收（Phase H）：`test/backend-acceptance`

模块依赖与允许生成时机见：`references/package.md` 与 `references/state.md`。

## 4. 谁能写 release-gate.md？谁只能产出回写片段？

结论：**只有主控会话（`meta` 台账）能写 `tracks/acceptance/release-gate.md`**。

- 各验收模块（`test/*-acceptance`）：
  - 只在各自 `ledgers/test/*-acceptance/ledger.csv` 内产出 `evidence_id`；
  - 并在 ledger 最后一行 `notes` 维护“回写片段”（<=3 行），供主控会话复制粘贴到 `release-gate.md#5.2 证据索引`。
- 主控会话：
  - 汇总各验收模块的回写片段与 evidence，完成 GO/NO-GO 裁决与风险登记。

写入边界与保留文件清单见：`references/write-scope.md`。

## 5. 与脚本门禁的关系

### 5.1 已覆盖的硬门禁（默认）

- `validate_package.py --require-finalized` 会要求：DONE 行的 `traceId/evidence_id/deliverable_refs` 非占位符，并检查 `task_node_id` 全局不重复。

这能阻止“完成了但无证据/不可追溯”的典型西瓜问题，但不会强制检查 Release Gate 的六步结构。

### 5.2 可选硬门禁（默认关闭）

如团队需要在交付/CI 中强制检查“六步结构与回链是否齐全”，可使用：`validate_package.py --require-quality-gates`（默认关闭，需显式启用）。

建议最小校验范围：

- `tracks/product/prd.md` 必须包含 `Pre-mortem` 小节；
- `tracks/acceptance/release-gate.md` 必须包含六步标题结构；
- 若启用了某类验收模块（`test/*-acceptance`），Release Gate 至少引用其 1 个 `evidence_id`（避免“验收做了但没回链”）。
