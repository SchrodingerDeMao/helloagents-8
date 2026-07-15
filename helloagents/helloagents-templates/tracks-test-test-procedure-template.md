# Test Procedure（执行步骤）

> 本文是“反西瓜六步门禁”的第 4 步载体：只写“如何执行 + 如何取证 + 如何复现”，不在这里做放行裁决（裁决在 `tracks/acceptance/release-gate.md` 汇总）。
>
> 反西瓜六步口径与 v9 落点说明见本技能 references：`anti-watermelon-6steps.md`。

## 0. 执行顺序（推荐）
1. 前端单端验收：`test/frontend-acceptance`（若启用）
2. 后端单端验收：`test/backend-acceptance`（若启用）
3. 联调验收 / 跨角色 UAT：`test/integration-acceptance`（FULLSTACK Phase H）
4. 主控会话汇总 evidence 到 `tracks/acceptance/release-gate.md`

## 1. 环境与账号
- [ ] 环境说明（版本/分支/部署地址）
- [ ] 账号与角色（只写获取方式与脱敏标识；禁止在文档写明文口令）
- [ ] 数据准备/清理方式（可复现）

## 2. 前端单端验收（test/frontend-acceptance）
> 前置条件：`frontend/static` 已完成并可运行静态交互。

- [ ] 核心路径：列表/详情/表单/操作
- [ ] 状态覆盖：加载/空/错误/权限/边界
- [ ] 证据：每条 DONE 必填 `evidence_id`（截图/录屏），并在 `deliverable_refs` 指向相关页面/PRD/交互口径

## 3. 后端单端验收（test/backend-acceptance）
> 前置条件：`backend/implementation` 已完成，接口可调用。

- [ ] 契约一致性：请求/响应字段、错误码、权限
- [ ] 事务/幂等/补偿（以 `interaction-model` 与 `api-spec` 为准）
- [ ] 性能/并发快检（最小）
- [ ] 证据：每条 DONE 必填 `evidence_id`（日志/请求回放/测试报告）

## 4. 联调验收/跨角色 UAT（test/integration-acceptance）
> 前置条件：已完成 `integration/fe-be` 对接与 handoff。

- [ ] 端到端闭环：角色、入口、动作、状态回显、通知/副作用
- [ ] 异常/边界/权限回归
- [ ] 证据：每条 DONE 必填 `evidence_id`（录屏 + 关键请求/日志）

## 5. evidence_id 与回写片段
- [ ] `evidence_id` 必须可复现（链接/文件名/存放位置），禁止占位符。
- [ ] 每个验收 ledger 最后一行 `notes` 维护“回写片段”（<=3 行），由主控会话复制到 `tracks/acceptance/release-gate.md#5.2 证据索引`。

## 6. Postmortem 触发与回流（按需）
- 触发：NO-GO / 回退 / 拒收 / 重大返工 / 事故阈值触发
- 落点：`helloagents/wiki/memories/**` + `wiki/memories/index.md`，并回链到 `release-gate.md`

