# Track: 前端实现与交互文档

## 上游真相源引用
- 前端交互流程：`tracks/ux/interaction-flow.mmd`
- 原型规格：`tracks/ui/prototype-spec.md`
- 原型交付：`tracks/ui/prototype-delivery.md`
- 最终对接口径：`tracks/integration/fe-be-contract.md`

## 页面与入口
- [待补充] 页面/路由入口

## 组件分层
- [待补充] 页面容器
- [待补充] 业务组件
- [待补充] 数据访问层

## 关键交互
- [待补充] 用户动作与反馈

## 逐功能交互矩阵（开工必备）
| traceId | 功能点 | 页面/入口 | 交互触发 | 关联接口 | 请求字段（含来源） | 回显字段/状态迁移 | 失败反馈与恢复动作 | 证据留存 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] |

## 页面动作与接口映射表
| page_id | 页面/模块 | action_name | interface_id | submit_fields | display_fields | hidden_context | evidence_id |
| --- | --- | --- | --- | --- | --- | --- | --- |
| [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] |

## 接口级前端联调任务矩阵（用于任务细分）
> 规则：每个 `interface_id` 对应 1 个前端联调任务；`task_id` 必须与 `backend/api-spec.md`、`integration/fe-be-contract.md` 保持一致。
> 规则：`P1` 只做页面壳与禁伪成功；`P2` 才允许真实接口成功态。

| task_id | interface_id | trace_id_refs | 页面/模块 | P2 前端联调动作 | case_id_refs | evidence_id |
| --- | --- | --- | --- | --- | --- | --- |
| TASK-DEMO-001 | IF-DEMO-001 | TRACE-DEMO-001 | 状态同步演示页 | 点击“同步状态”按钮并刷新结果区域 | CASE-DEMO-001 | EVID-DEMO-001 |

## 前端字段冻结表
| interface_id | field_id | field_scope | page_element | control_type | candidate_source | submit_mapping | display_mapping | freeze_state |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] |

## 受众判定与界面分层
- [待补充] 当前页面/入口属于 `END_USER / TECHNICAL / MIXED` 哪一种。

## 功能点闭环卡对齐
- [待补充] 逐页面引用 `tracks/integration/fe-be-contract.md#功能点五字段闭环卡（强制）`。

## 技术字段隐藏策略
- [待补充] 哪些 `*Id/*Ids/*Code/*Uuid` 字段只作为隐藏提交值存在；哪些仅技术角色可见。

## 最终交付预期
- [待补充] 页面完成后的用户可见能力与交互结果

## 与高保真原型对齐
- [待补充] 对齐的原型源码工程目录、页面路径、关键交互差异说明
