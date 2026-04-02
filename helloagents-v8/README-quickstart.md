# HelloAgents_v8 Quick Start

> 这是一份对外精简版说明，帮助第一次接触 `HelloAgents_v8` 的人快速理解：这个技能是干什么的、什么时候用、怎么推进。
>
> 本文档只用于阅读说明，不参与技能执行；真正的执行规则仍以 `SKILL.md`、`references/*` 与 `scripts/*` 为准。

## 1. 这是什么

`HelloAgents_v8` 是一个“文档先行 + 原型按需 + 多代理并行开发 + 主代理统一收口 + 内置 CSV 执行模式”的工程化技能。

它的核心目标不是“尽快开始写代码”，而是先把需求、流程、接口、测试、验收条件收口清楚，再进入正式开发。
默认方案包目录为 `helloagents/plan_v2/YYYYMMDDHHMM_<feature>/`。

## 2. 适合什么场景

- 新功能开发
- 跨前后端联动改造
- 需要产品文档、接口文档、测试文档、验收门禁的任务
- 需要前后端并行开发，但又不希望边做边猜口径的任务

## 3. 不适合什么场景

- 单文件、小范围 tweak
- 纯调研，不需要落地
- 明确要求跳过方案包、直接热修的任务

## 4. v8.3 已落地增强

- 新建 v2 方案包默认启用渐进式披露与接口级任务模式。
- `outputs/task.md`、`validate_package.py`、`export_plan_to_issues_csv.py` / `helloagents_plan_to_issues_csv.mjs` 已围绕接口级矩阵、`progressive_contract` 与 `interface_matrix / task_headings` 双模式联动。
- 这些增强项的字段默认值、脚本行为与兼容语义统一以 `references/package.md`、`references/scoring.md` 与 `references/state.md` 为准；本说明不再重复完整枚举。

## 5. 标准阶段

`HelloAgents_v8` 默认按下面 4 个阶段推进：

- **阶段 A：需求澄清、文档先行与方案冻结**
- **阶段 B：原型专项澄清/冻结/放行（按需）**
- **阶段 C：正式并行开发**
- **阶段 D：跨角色 UAT、Release Gate 与主代理收口**

说明：
- 如果不需要高保真原型，任务视图会裁剪为 `A → B → C`；完整四阶段口径下的“阶段 C / 阶段 D”应按 `references/state.md` 映射理解为“阶段 B / 阶段 C”。
- `prototype_intent=NOT_REQUIRED` 只表示“不走原型阶段”，不表示“无前端实现任务”；正式前端是否需要实现，仍由 `owner-matrix` 与已冻结的接口级矩阵共同决定；若接口矩阵暂无有效行，再回退参考 `execution-packets`。
- `CODE_QUALITY_ONLY`、状态主源模式、`ledger` 预留语义与 `outputs/task.md` 的编号展开规则，统一以 `references/state.md`、`references/package.md` 与相关脚本为准；本页不再展开完整细则。

## 6. 每个阶段做什么

- 阶段 A：冻结需求、流程、接口、测试与发布门禁。
- 阶段 B（按需）：冻结原型类型、源码/导出目录与专项评审结果。
- 阶段 C：基于 `owner-matrix`、接口级矩阵与 `execution-packets` 受控并行开发。
- 阶段 D：由主代理串行完成跨角色 UAT、Release Gate 更新、知识库同步与最终收口。
- 详细阶段说明与原型语义统一看 `references/final-skill-guide.md`；其余规则正文从 `references/index.md` 进入。

## 7. 多代理是怎么分工的

- 主代理负责调度、裁决、签发写入、测试、验收与共享状态源回写。
- 只读代理负责产品、UI、文档、测试、风险与证据收敛。
- 写入代理只按 `write_packet` 落正式代码；原型写入代理只处理原型工程与导出物。
- 完整角色边界与发包规则，统一以 `references/multi_agent.md` 为准。

## 8. 你只需要记住的 4 个记忆点

- 执行细则统一从 `references/index.md` 进入规则正文；本页只保留上手摘要与入口导航。
- 先冻结 `tracks/*`，再进入正式写码；需要原型时，先放行原型，再做正式前端实现。
- 默认主视图是 `outputs/task.md`；只有需要表格化分派、筛选、跨会话续接时，再导出 `issues/*.csv`。
- 导出 CSV 或执行状态同步前，先运行一次 `harden_package.py`，确保 `outputs/task.md` 已注入稳定 `task_node_id`。

## 9. 最常见的完整路径

- `evaluate`：判断是不是要走完整方案 C
- `analyze`：收敛真相源、影响面与风险
- `design`：完成阶段 A，按需完成阶段 B，并生成 outputs
- `develop`：完成阶段 C 与阶段 D

## 10. 想深入看什么

- 完整技能入口：`SKILL.md`
- 方案包结构与门禁：`references/package.md`
- 多代理协作：`references/multi_agent.md`
- 状态主源：`references/state.md`
- 导航总表：`references/index.md`

## 11. 从哪一步开始

- 首次接触：`README-quickstart.md` → `references/index.md` → `references/final-skill-guide.md`
- 日常执行：`references/commands.md` → `references/multi_agent.md`；需要核对结构或门禁时，再从 `references/index.md` 进入对应正文。
- CSV 台账流：先 `harden_package.py` → 再 `export_plan_to_issues_csv.py` → 需要显式同步时用 `sync_task_and_csv_status.py`（面向已生成 `outputs/task.md` 的 v2 方案包）

## 12. `outputs/task.md` 和 `issues/*.csv` 怎么选

- 默认先看 `outputs/task.md`，因为它是 `TASK_MASTER` 下的人类主视图。
- 需要表格化分派、筛选、跨会话续接时，再导出并使用 `issues/*.csv`。
- `TASK_MASTER / CSV_MASTER`、冲突策略与 `release-gate` 回写边界都属于执行规则正文；本节只保留“先看主视图，必要时再导出 CSV”的选视图原则。
- `phase` 只是 CSV 台账里的分派维度，不等同于 `CURRENT_STAGE`。
- 若要宣称“已完成交付”，最终仍看 `validate_package.py --require-finalized`。

## 13. 评分怎么看

- `stage_scores`：阶段成熟度。
- `stage_gate.start_gate`：能不能进入正式开工。
- `final_gate`：能不能宣称完成交付。
- 细则与阻断项属于执行规则正文；本节只保留三个评分名词的快速理解。

## 14. 一句话总结

如果你希望团队按“先收口、再并行、最后统一验收”的方式推进复杂任务，`HelloAgents_v8` 就是为这个目的设计的。
