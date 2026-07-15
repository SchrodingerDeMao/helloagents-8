# FE-BE Contract（对接口径冻结：{{FEATURE}}）

> 上游真相源：
> - `tracks/product/requirement-source.md`
> - `tracks/frontend/implementation-and-interaction.md`（如已启用前端模块）
> - `tracks/backend/api-spec.md`（如已启用后端模块）
> - `tracks/data/interaction-model.md`

## 技能联动（自动）
<!-- HA_AUTO:BEGIN skill-bindings:SKILL_BINDINGS_INTEGRATION:v1 -->
{{SKILL_BINDINGS_INTEGRATION}}
<!-- HA_AUTO:END skill-bindings:SKILL_BINDINGS_INTEGRATION:v1 -->

## 对接范围
- [ ] 本次对接覆盖的页面、接口、状态与边界

## 字段映射（强制）
- [ ] 页面字段 ↔ 接口字段 ↔ 展示口径（必须可回链到 `api-spec` 的请求/响应字段冻结表）

## 表单字段映射冻结（强制）
> 终端用户可编辑字段按“页面字段 / 控件类型 / 候选数据源 / 展示字段 / 提交字段 / 隐藏上下文 / 是否允许直输技术字段”冻结。
> 若字段是“关联对象”：必须冻结“提交字段（通常是 *Id）+ 展示字段（通常是 *Name/label/code/status）”，禁止仅靠直输外键 id 完成功能。

- [ ] 映射表（可用表格或逐项列表，必须可追溯）

## 展示字段映射冻结（强制）
> 列表列 / 详情项 / 标签 / 导出字段按“页面元素 / 接口字段 / 展示文案 / 技术字段是否隐藏 / 技术角色例外 / 空值策略”冻结。

- [ ] 映射表（可用表格或逐项列表，必须可追溯）

## 功能点五字段闭环卡（强制）
| traceId | 功能点 | 谁发起 | 谁可见 | 谁处理 | 数据从哪来（接口/表/字段/事件） | 证据怎么留（截图/响应/日志/SQL） |
| --- | --- | --- | --- | --- | --- | --- |
| [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] |

## 需求 / 契约 / 测试 / 证据追溯矩阵
| traceId | prdFeature | apiContract | testCase | releaseGate | evidence |
| --- | --- | --- | --- | --- | --- |
| [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] |

## 接口级四链路矩阵（traceId -> interfaceId -> caseId -> evidenceId）
> 规则：本表是接口级 SSOT；`frontend/backend/integration/test/ledger` 都按 `task_id + interface_id` 对齐。
> 规则：`trace_id_refs` 允许多值，但 `interface_id` 必须唯一；若同一接口服务多个功能点，只保留一行并在 `trace_id_refs` 合并。

| interface_id | task_id | trace_id_refs | method/path | case_id_refs | evidence_id | release_gate_refs |
| --- | --- | --- | --- | --- | --- | --- |
| [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] |

## 接口级字段冻结差异表（如有）
| interface_id | field_id | field_scope | current_freeze_state | allowed_change | diff_reference | owner |
| --- | --- | --- | --- | --- | --- | --- |
| [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] |

## 关联实体对接口径（强制）
- [ ] 对接口径必须包含关联实体展示字段：若页面展示关联实体名称/编码/状态，必须在响应字段冻结与字段映射中写清来源与路径。
- [ ] 禁止“只返外键 id、让前端再打接口补齐展示字段”；如确需拆接口，必须给出后端聚合接口方案与迁移计划，避免前端 N+1。

## 并行开发就绪判定（可选）
parallel_ready=[待补充]
| item | value | basis |
| --- | --- | --- |
| parallel_ready | [待补充] | 仅当接口/字段/映射冻结完备才允许 TRUE |

## 逐功能接口/字段/交互/测试总矩阵（开工必备）
| traceId | 功能点 | 接口契约（api-spec） | 字段口径（请求/响应/展示） | 交互口径（页面/动作/状态） | 测试口径（test-cases/test-procedure） | 放行门禁（release-gate） | 证据锚点 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] |

## 冻结结论
- [ ] 当前对接口径冻结点（接口/字段/映射/异常态/空值策略）
