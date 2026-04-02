# Track: 后端接口文档

## 上游真相源引用
- 产品文档：`tracks/product/prd.md`
- 前后端对接口径：`tracks/integration/fe-be-contract.md`

## 接口清单
- [待补充] 接口名称与路径

## 请求定义
- [待补充] Method、参数、校验规则

## 接口级功能点任务矩阵（单接口单任务，强制）
> 规则：`task_id/interface_id` 是接口级任务主键，后续 `execution-packets`、`integration`、`test-cases`、`outputs/task.md` 都按这组主键回链。
> 规则：同一路径若服务多个 `traceId`，`trace_id_refs` 写并集，但接口任务仍只保留 1 行。
> 规则：未在当前文档显式冻结的方法或路径不得新增；若需扩展，先在本表补齐再进入执行包。

| task_id | interface_id | trace_id_refs | method | path | auth | 幂等/并发约束 | case_id_refs | evidence_id |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| TASK-DEMO-001 | IF-DEMO-001 | TRACE-DEMO-001 | POST | /api/demo/status-sync | loginRequired | request_id 幂等 | CASE-DEMO-001 | EVID-DEMO-001 |

## 请求字段冻结表
| interface_id | field_id | trace_id_refs | json_path | type | required | source | enum_or_range | mutable_stage | freeze_state | freeze_version |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] |

## 响应字段冻结表
| interface_id | field_id | trace_id_refs | json_path | type | visible_to | display_mapping | empty_strategy | mutable_stage | freeze_state | freeze_version |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] |

## 逐功能接口/字段矩阵（开工必备）
| traceId | 功能点 | API Path | Method | 请求字段（必填/选填/来源） | 响应字段（展示/提交回填） | 错误码与异常态 | 鉴权/权限 | 幂等/并发约束 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] |

## 用户可见面契约
- [待补充] 区分“用户直输字段 / 选择器字段 / 列表展示字段 / 详情展示字段 / 系统生成字段 / 隐藏上下文字段”。

## 接口级后端 DoD（强制）
- [ ] 每个 `task_id` 都绑定 `method + path + auth + case_id + evidence_id`。
- [ ] 每个 `task_id` 都能在 `integration` 的接口级四链路矩阵中找到同名 `interface_id`。
- [ ] 每个 `task_id` 都必须出现在 `execution-packets` 的同名子任务清单中，否则 `outputs/task.md` 只能停留在 WP 粒度。

## 功能点闭环卡对齐
- [待补充] 以 `tracks/integration/fe-be-contract.md#功能点五字段闭环卡（强制）` 为 SSOT，对齐每个功能点的 `谁发起 / 谁可见 / 谁处理 / 数据从哪来 / 证据怎么留`

## 列表契约冻结表
| traceId | 端别（PC管理端/移动管理端/PC用户端/移动用户端） | 页面/视图 | 展示字段（列头/卡片字段） | 数据来源（接口+响应路径） | 权限可见 | 状态口径 | 动作承载方式 | 可测证据（截图+接口返回/日志） |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] |

## 响应定义
- [待补充] 返回字段、业务状态、错误码

## 权限与约束
- [待补充] 角色、权限、边界条件

## 兼容与迁移
- [待补充] 版本与兼容说明
