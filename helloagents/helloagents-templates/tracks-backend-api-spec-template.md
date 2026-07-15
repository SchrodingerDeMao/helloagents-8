# API Spec（后端接口冻结：{{FEATURE}}）

> 上游真相源：`tracks/product/requirement-source.md`、`tracks/data/schema-baseline.md`、`tracks/data/interaction-model.md`
> 对接口径（如已启用）：`tracks/integration/fe-be-contract.md`

## 技能联动（自动）
<!-- HA_AUTO:BEGIN skill-bindings:SKILL_BINDINGS_BACKEND:v1 -->
{{SKILL_BINDINGS_BACKEND}}
<!-- HA_AUTO:END skill-bindings:SKILL_BINDINGS_BACKEND:v1 -->

## 接口清单
- [ ] 接口注册（method/path）

## 接口级功能点任务矩阵（单接口单任务，强制）
> 规则：`task_id/interface_id` 是接口级任务主键；后续 `integration/test/ledger` 以这组主键回链。
> 规则：同一接口服务多个 `traceId`，`trace_id_refs` 写并集，但 `interface_id` 必须唯一。
> 规则：未在当前文档显式冻结的方法或路径不得新增；若需扩展，先在本表补齐并回写相关 SSOT 再进入实现。

| task_id | interface_id | trace_id_refs | method | path | auth | 幂等/并发约束 | case_id_refs | evidence_id |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] |

## 请求字段冻结表
| interface_id | field_id | field_scope | trace_id_refs | json_path | type | required | source | enum_or_range | mutable_stage | freeze_state | freeze_version |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] |

## 响应字段冻结表（含关联实体展示字段）
> `field_scope` 建议取值：`SELF` / `RELATED(<entity>)`。

| interface_id | field_id | field_scope | trace_id_refs | json_path | type | visible_to | display_mapping | empty_strategy | mutable_stage | freeze_state | freeze_version |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] |

## 逐功能接口/字段矩阵（开工必备）
| traceId | 功能点 | API Path | Method | 请求字段（必填/选填/来源） | 响应字段（展示/提交回填） | 错误码与异常态 | 鉴权/权限 | 幂等/并发约束 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] |

## 用户可见面契约（强制）
- [ ] 区分并冻结：用户直输字段 / 选择器字段（提交引用）/ 列表展示字段 / 详情展示字段 / 系统生成字段 / 隐藏上下文字段。
- [ ] 禁止把 `*Id/*Ids/*Code/*Uuid` 当作终端用户直输字段；若是 TECHNICAL 页面允许直显，必须写清访问边界与原因。
- [ ] 禁止响应直出 `null`（END_USER / MIXED 的业务入口）：冻结 `empty_strategy`（占位/默认值/空态策略），并在测试用例覆盖。

## 关联实体展开策略（强制）
> 目的：避免“只返外键 id，前端没法展示/必须额外打接口”，同时避免前端 join 多接口拼口径。

- [ ] 若请求/响应涉及关联对象：必须冻结“提交字段（通常是 *Id） + 展示字段（通常是 *Name/label/code/status）”。
- [ ] 列表/详情接口默认返回展示所需的关联实体信息（至少包含页面展示字段）；禁止让前端为了展示而循环请求（N+1）。
- [ ] 若同一页面需要组合多个领域数据才能形成展示口径：优先提供后端聚合返回展示 VO（而不是要求前端拼口径）。

## 列表契约冻结表（如适用）
| traceId | 端别（PC管理端/移动管理端/PC用户端/移动用户端） | 页面/视图 | 展示字段（列头/卡片字段） | 数据来源（接口+响应路径） | 权限可见 | 状态口径 | 动作承载方式 | 可测证据（截图+接口返回/日志） |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] |

## 响应定义
- [ ] 返回字段、业务状态、错误码（含空值策略）

## 权限与约束
- [ ] 角色、权限、边界条件（含字段级可见性）

## 兼容与迁移
- [ ] 版本与兼容说明（若涉及历史字段/兼容行为，必须写清）

## 接口与数据流映射
- [ ] traceId -> table -> action（与 `interaction-model` 对齐）
