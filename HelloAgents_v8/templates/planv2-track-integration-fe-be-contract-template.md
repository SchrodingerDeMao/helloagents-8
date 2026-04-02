# Track: 前后端对接文档

## 上游真相源引用
- 前端实现与交互文档：`tracks/frontend/implementation-and-interaction.md`
- 后端接口文档：`tracks/backend/api-spec.md`

## 对接范围
- [待补充] 本次对接覆盖的页面、接口、状态与边界

## 字段映射
- [待补充] 页面字段 ↔ 接口字段 ↔ 展示口径

## 表单字段映射冻结
- [待补充] 终端用户可编辑字段按“页面字段 / 控件类型 / 候选接口 / 展示字段 / 提交字段 / 隐藏上下文 / 是否允许直输技术字段”冻结

## 展示字段映射冻结
- [待补充] 列表列 / 详情项 / 标签 / 导出字段按“页面元素 / 接口字段 / 展示文案 / 技术字段是否隐藏 / 技术角色例外”冻结

## 功能点五字段闭环卡（强制）
| traceId | 功能点 | 谁发起 | 谁可见 | 谁处理 | 数据从哪来（接口/表/字段/事件） | 证据怎么留（截图/响应/日志/SQL） |
| --- | --- | --- | --- | --- | --- | --- |
| [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] |

## 需求 / 契约 / 测试 / 证据追溯矩阵
| traceId | prdFeature | apiContract | testCase | releaseGate | evidence |
| --- | --- | --- | --- | --- | --- |
| [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] |

## 接口级四链路矩阵（traceId -> interfaceId -> caseId -> evidenceId）
> 规则：本表是接口级 SSOT；`frontend / backend / integration / test-cases / execution-packets` 都按 `task_id + interface_id` 对齐。
> 规则：`trace_id_refs` 允许多值，但 `interface_id` 必须唯一；若同一接口服务多个功能点，只保留一行并在 `trace_id_refs` 合并。
> 规则：`release_gate_refs` 多值仅使用 `、`、`，`、`,`、`;` 或换行分隔；路径中的 `/` 必须保留原样，标准值形如 `tracks/acceptance/release-gate.md#<门禁标题>`。

| interface_id | task_id | trace_id_refs | method/path | case_id_refs | evidence_id | release_gate_refs |
| --- | --- | --- | --- | --- | --- | --- |
| [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] |

## 接口级字段冻结差异表
| interface_id | field_id | field_scope | current_freeze_state | allowed_change | diff_reference | owner |
| --- | --- | --- | --- | --- | --- | --- |
| [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] |

## 并行开发就绪判定
| item | value | basis |
| --- | --- | --- |
| task_api_granularity | [待补充] | `manifest.md` |
| granularity_level | [待补充] | `manifest.md` |
| parallel_unit | [待补充] | `manifest.md` |
| parallel_ready | [待补充] | 仅当全部变更接口达到 `L2` 才允许切为 `TRUE` |

## 逐功能接口/字段/交互/测试总矩阵（开工必备）
| traceId | 功能点 | 接口契约（api-spec） | 字段口径（请求/响应/展示） | 交互口径（页面/动作/状态） | 测试口径（test-cases/test-procedure） | 放行门禁（release-gate） | 证据锚点 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] |

## 冻结结论
- [待补充] 当前对接口径冻结点
