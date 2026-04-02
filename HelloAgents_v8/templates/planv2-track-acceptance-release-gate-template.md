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
[终端用户可见面门禁默认条目]

## Release Gate 放行门禁
[Release Gate 放行门禁默认条目]

## 接口与知识库门禁
[接口与知识库门禁默认条目]
[接口与知识库门禁附加条目]

## 放行结论（必填）
[放行结论条目]

## 复盘门禁（Blameless Postmortem）
- [ ] 若命中事故/阻断阈值，已完成无责复盘并回填改进行动
- [-] 若本轮未命中事故/阻断阈值，本节显式标记为 `[-]` 并注明“无需触发”
