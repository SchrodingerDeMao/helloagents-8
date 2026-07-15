# 决策ID（Decision ID）约定（HelloAgents v9）

> 目的：把关键取舍写成可引用编号，便于后续排查/复盘/回归回答“为什么这么做”。  
> 说明：本约定不改变 v9 的脚本门禁；它是团队协作的可追溯增强件。

## 1. 什么时候需要写 Decision ID

满足任一条件，建议写至少 1 条：

- 有 2 条以上可行方案，需要权衡取舍（性能/复杂度/兼容/成本）。
- 口径类冻结发生变化（字段语义/状态迁移/幂等策略/权限规则）。
- 引入新依赖或长期存在的架构决策（存储/消息/缓存/网关/鉴权策略）。
- 需要明确回滚/降级路径（尤其是有数据写入副作用的变更）。

## 2. 编号规则（推荐）

**格式：**`{package_name}#D{NNN}`

- `package_name`：方案包目录名（如 `202603201530_user-center-refactor`）
- `NNN`：三位序号，从 `001` 递增（同一方案包内递增即可）

示例：

- `202603201530_user-center-refactor#D001`
- `202603201530_user-center-refactor#D002`

## 3. 写在哪里（推荐落点）

优先写在承载该决策的 tracks 文档中（真相源侧），例如：

- 产品/业务取舍：`tracks/product/prd.md`
- 数据模型取舍：`tracks/data/schema-baseline.md`
- 事务/幂等/补偿取舍：`tracks/data/interaction-model.md`
- 对接取舍：`tracks/integration/fe-be-contract.md`（若启用）
- 单端实现取舍：`tracks/frontend/implementation-and-interaction.md` / `tracks/backend/api-spec.md`（若启用）

然后在执行层（ledger）里“引用”即可，不要把决策正文写进 CSV：

- 在 `ledgers/**/ledger.csv` 的 `notes` 或 `deliverable_refs` 中引用：`decision=<DecisionID>`

## 4. 最小记录模板（可复制）

```md
### {package_name}#D001: {决策标题}
**上下文:** {背景与问题}
**决策:** {核心决策}
**理由:** {为什么这么选}
**替代方案:** {方案A/方案B} → 拒绝原因: {原因}
**影响:** {后果、风险、兼容性}
**回滚/降级:** {开关/回滚步骤/数据兼容策略}
```

## 5. 与追溯字段的关系（建议）

- `traceId`：优先用来承载“需求/用例/接口/证据”的追溯链路，不建议塞入 Decision ID。  
- Decision ID 更适合作为 `notes` 的结构化 token：`decision=...`，便于搜索与汇总。

