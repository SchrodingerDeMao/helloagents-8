# Track: 测试步骤文档

## 上游真相源引用
- 测试用例文档：`tracks/test/test-cases.md`
- Release Gate 与主代理收口门禁：`tracks/acceptance/release-gate.md`

## 前置条件
- [待补充] 环境、账号、数据准备
- [待补充] 若需要高保真原型，先确认原型工程、导出物、专项评审结论与“原型已放行、允许进入正式开发”的切换结论均可访问

## 执行步骤
1. [待补充] 步骤一
2. [待补充] 步骤二

## 预期结果
- [待补充] 每步预期结果

## 失败回溯
- [待补充] 日志、截图、定位入口

## 接口级证据模板命名规则
- `task_id`：接口级任务主键或 release-gate 条目主键。
- `case_id`：直接复用 `test-cases.md` 中的 `TC-*`。
- `evidence_id`：统一采用 `EV-<task_id>-<TYPE>-<YYYYMMDDHHmm>-<SEQ>`。

## 接口级证据索引行模板
| task_id | case_id | trace_id | interface_id | evidence_id | type | executor | executed_at | artifact_path | result | blocking_item | next_action |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] |

## 补证模板（复制即用）
- task_id: [待补充]
- case_id: [待补充]
- trace_id: [待补充]
- interface_id: [待补充]
- evidence_id: [待补充]
- steps: [待补充]
- result: [待补充]
- artifact_path: [待补充]
- blocking_item: [待补充]
- next_action: [待补充]

## 跨角色 UAT 执行步骤
- [待补充] 覆盖学习者、管理员、审核者等角色的端到端执行步骤与证据回链。

## Blameless Postmortem 触发与回流
- [待补充] 命中阻断、回退、用户拒收、字段冻结破坏或接口契约漂移时，补齐复盘入口与回流动作。
