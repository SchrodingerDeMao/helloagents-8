# Track: Release Gate 与主代理收口门禁

## Pre-mortem 门禁
- [ ] 已冻结失败场景、触发信号、预防动作与回滚入口

## DoD 冻结门禁
- [ ] `execution-packets` 的 DoD、证据、禁止改动范围已冻结

## 契约 / 追溯矩阵门禁
- [ ] `prd / frontend / backend / integration / test` 的追溯矩阵已闭环
- [ ] `manifest` 已冻结 `@progressive_disclosure / @granularity_level / @task_api_granularity / @field_freeze_mode`
- [ ] `backend / frontend / integration` 三处接口级矩阵已对齐 `task_id + interface_id`

## 跨角色 UAT 门禁
- [ ] 关键角色的端到端链路已具备执行与回填入口

## 终端用户可见面门禁
- [ ] 当前 `@audience_scope=UNKNOWN`，需先澄清是否存在终端用户入口，再决定终端用户可见面门禁是否可转为 `[-]`。

## Release Gate 放行门禁
- [ ] `interface_registry_coverage`：每个变更接口均存在唯一 `interface_id`
- [ ] `field_registry_coverage`：每个变更接口均存在请求/响应字段冻结记录
- [ ] `task_node_coverage`：`outputs/task.md / execution-packets / integration / test-cases` 均可回链到同一 `interface_id`
- [ ] `parallel_ready_coverage`：仅当全部变更接口达到 `L2` 才允许 `@parallel_ready=TRUE`

## 接口与知识库门禁
- [ ] 若存在接口契约变化（路径 / 入参 / 返回 / 权限 / 业务语义），已同步 `helloagents/wiki/api.md` 与 `helloagents/CHANGELOG.md` 或等价知识库文件；若本轮无接口契约变化，请显式改为 `[-]` 并注明“无需触发”。
- [ ] 原型评审结论、接口冒烟记录、联调回归结果、备份恢复记录已完成归档

## 放行结论（必填）
- [ ] 放行结论、风险残留、回滚说明已明确并可追溯

## 复盘门禁（Blameless Postmortem）
- [ ] 若命中事故/阻断阈值，已完成无责复盘并回填改进行动
- [-] 若本轮未命中事故/阻断阈值，本节显式标记为 `[-]` 并注明“无需触发”
