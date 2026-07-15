# Frontend（静态实现与交互）

> 上游真相源：`tracks/product/requirement-source.md`、`tracks/data/schema-baseline.md`、`tracks/data/interaction-model.md`

## 技能联动（自动）
<!-- HA_AUTO:BEGIN skill-bindings:SKILL_BINDINGS_FRONTEND:v1 -->
{{SKILL_BINDINGS_FRONTEND}}
<!-- HA_AUTO:END skill-bindings:SKILL_BINDINGS_FRONTEND:v1 -->

## 上游真相源引用（可选补充）
- 交互流程（如已启用）：`tracks/ux/interaction-flow.mmd`
- 原型规格/交付（如已启用）：`tracks/ui/prototype-spec.md`、`tracks/ui/prototype-delivery.md`
- 对接口径（如已启用）：`tracks/integration/fe-be-contract.md`

## 页面与入口
- [ ] 页面/路由入口（含文件入口映射）

## 组件分层（强制）
- [ ] 页面容器（编排）
- [ ] 业务组件（复用）
- [ ] 数据访问层（api/client）

## 关键交互
- [ ] 用户动作与反馈（加载/空态/错误/成功/禁用）

## 逐功能交互矩阵（开工必备）
| traceId | 功能点 | 页面/入口 | 交互触发 | 关联接口 | 请求字段（含来源） | 回显字段/状态迁移 | 失败反馈与恢复动作 | 证据留存 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] |

## 页面动作与接口映射表
| page_id | 页面/模块 | action_name | interface_id | submit_fields | display_fields | hidden_context | evidence_id |
| --- | --- | --- | --- | --- | --- | --- | --- |
| [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] |

## 字段录入方式矩阵（禁止裸技术字段直输）
> 说明：
> - 当业务字段是“关联对象”时，必须明确候选数据源与选择器类型（picker/select/autocomplete/tree-select 等），不得让终端用户直接输入 `*Id/*Code/*Uuid` 等裸技术字段。
> - 面向终端用户的页面（END_USER / MIXED 的业务入口），默认不允许直输技术字段；如确需直输，必须在“受众判定与界面分层”中写清理由与访问边界。

| 页面/模块 | 页面元素 | 业务字段 | 控件类型 | 候选数据源 | 提交字段 | 隐藏上下文 | 是否允许直输技术字段 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] |

## 终端用户可见面矩阵
| 页面/视图 | 场景 | 可见字段/文案 | 数据来源 | 技术字段是否隐藏 | 技术角色例外 |
| --- | --- | --- | --- | --- | --- |
| [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] |

## 前端字段冻结表（含关联实体字段）
> `field_scope` 建议取值：`SELF` / `RELATED(<entity>)`。

| interface_id | field_id | field_scope | page_element | control_type | candidate_source | submit_mapping | display_mapping | freeze_state |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] |

## 受众判定与界面分层
- [ ] 当前页面/入口属于 `END_USER / TECHNICAL / MIXED` 哪一种；如为 `MIXED`，必须拆清业务入口与技术入口的边界

## 技术字段隐藏策略
- [ ] 默认隐藏的技术字段模式：`*Id/*Ids/*Code/*Uuid`（如允许展示，必须注明“技术角色例外”与原因）
- [ ] 禁止列表/详情直出 `null`：必须有占位/空态/默认值策略（并在测试用例中覆盖）

## 关联实体字段冻结规则（强制）
- [ ] 关联对象选择：冻结“候选数据源 → 控件类型 → 提交字段（通常是 *Id） → 展示字段（通常是 *Name/label） → 隐藏上下文”
- [ ] 关联对象展示：若页面展示关联实体字段（如名称、编码、状态），必须把这些字段纳入 `display_fields` 与“前端字段冻结表”，并对齐 `schema-baseline` 与（如已启用）`fe-be-contract`
- [ ] 禁止以“输入外键 id”代替业务选择器；如确为 TECHNICAL 页面，必须在“受众判定与界面分层”中写清理由与访问边界

## 最终交付预期
- [ ] 页面完成后的用户可见能力与交互结果（含证据入口）

