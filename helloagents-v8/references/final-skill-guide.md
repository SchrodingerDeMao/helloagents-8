# HelloAgents_v8 最终技能说明

> 文档定位：这是 `HelloAgents_v8` 的最终说明文档，用于帮助人快速理解技能目标、阶段流转、门禁、角色分工与使用方式。
>
> 影响边界：本文件属于说明性文档，不参与脚本执行、不参与模板渲染、不改变技能路由；真正影响执行行为的仍然是 `SKILL.md`、各阶段 `SKILL.md`、`package.md`、`multi_agent.md`、`collaboration-blueprint.md` 与 `../scripts/*`。

## 1. 技能定位

`HelloAgents_v8` 的目标，是把“先写代码再补文档”的开发方式，升级为“文档先行、原型按需、渐进式披露、接口级任务拆分、正式并行开发、主代理统一收口”的标准工程流。
默认方案包目录为 `helloagents/plan_v2/YYYYMMDDHHMM_<feature>/`。
新建 v2 方案包默认启用渐进式披露：`manifest.md` 会自动写入 `@progressive_disclosure=ENABLED`、`@granularity_level=L0`、`@task_api_granularity=INTERFACE`、`@field_freeze_mode=REQUEST_RESPONSE`、`@score_refine_mode=ENABLED`、`@parallel_unit=INTERFACE`、`@parallel_ready=FALSE`、`@interface_id_strategy=METHOD_PATH`、`@field_id_strategy=INTERFACE_DIRECTION_PATH`。

它适合以下场景：
- 新功能开发
- 跨前后端联动改造
- 需要产品文档、对接文档、测试文档、发布门禁的任务
- 需要多代理分工，但又必须由主代理统一裁决和验收的任务

它不适合以下场景：
- 单文件、小范围 tweak
- 纯只读调研
- 用户明确要求跳过方案包、只做紧急热修

### 1.1 推荐阅读路径

- 阅读顺序统一由 `index.md` 维护；本文只负责解释技能定位、阶段边界与门禁摘要，不再重复导航文档里的阅读顺序。
- 日常使用时优先按 `index.md` 的“日常执行”路径阅读：`package.md` → `commands.md` → `multi_agent.md`；需要补充状态主源与枚举细节时再看 `state.md`。

## 2. 标准阶段流转

`HelloAgents_v8` 统一使用阶段化执行视图：

- 阶段 A：需求澄清、文档先行与方案冻结
- 阶段 B：原型专项澄清/冻结/放行（按需）
- 阶段 C：正式并行开发
- 阶段 D：跨角色 UAT、Release Gate 与主代理收口

其中：
- 若 `prototype_intent=REQUIRED`，则任务视图是 `A → B → C → D`。
- 若 `prototype_intent=NOT_REQUIRED`，则任务视图裁剪为 `A → B → C`；完整四阶段文档里的“阶段 C / 阶段 D”应按 `state.md` 映射理解为“阶段 B / 阶段 C”。
- `prototype_intent=NOT_REQUIRED` 只表示“不走原型阶段”，不表示“无前端实现任务”；正式前端是否需要实现，仍由 `tracks/implementation/owner-matrix.md` 与已冻结的接口级矩阵共同决定；若接口矩阵暂无有效行，再回退参考 `tracks/implementation/execution-packets/*.md`。
- `@acceptance_mode=CODE_QUALITY_ONLY`、状态主源模式与其余执行细节统一以 `state.md` 为准；本节不再重复展开。

### 2.1 v8.3 已落地增强

- v8.3 的核心增强可以概括为三点：渐进式披露、接口级任务展开、CSV/状态同步闭环。
- 详细到“读哪几份矩阵、脚本如何回退、`progressive_contract` 含哪些字段、旧包如何兼容”的规则，统一以 `package.md`、`scoring.md` 与 `state.md` 为准。
- 本文只保留阅读路径与概念摘要，不再复制完整脚本行为清单。

## 3. 每个阶段到底做什么

本节只保留“阶段目标 + 主入口”，详细的轨道清单、门禁阈值、原型字段、接口矩阵与脚本行为统一收敛到 `package.md` 与各阶段 `SKILL.md`。

### 3.1 阶段 A：需求澄清、文档先行与方案冻结

- 目标：冻结产品、研发、测试三侧真相源，并完成进入正式开发前的文档门禁。
- 重点：收口 `prd / flow / frontend / backend / integration / test / release-gate` 等核心轨道。
- 详见：`package.md`、`helloagents-v8-design/SKILL.md`。

### 3.2 阶段 B：原型专项澄清/冻结/放行（按需）

- 目标：仅在需要高保真原型时启用，用于清零原型类型、框架同步、源码目录、导出目录与专项评审的不确定项。
- 边界：`ha_prototype_writer` 只处理原型工程与导出物，不承接正式前端代码。
- 详见：`package.md`、`helloagents-v8-design/SKILL.md`、`ui/prototype-delivery` 相关轨道。

### 3.3 阶段 C：正式并行开发

- 目标：基于 `owner-matrix`、接口级矩阵与 `execution-packets` 拆分正式前后端写入任务，并受控并行推进。
- 原则：接口模式优先按接口矩阵展开；仅在接口矩阵无有效行时回退到 `execution-packets/*.md`。
- 详见：`package.md`、`helloagents-v8-develop/SKILL.md`、`multi_agent.md`。

### 3.4 阶段 D：跨角色 UAT、Release Gate 与主代理收口

- 目标：由主代理串行完成跨角色 UAT、`release-gate` 更新、知识库同步与最终收口。
- 原则：验收收口与共享状态源回写不外发给子代理。
- 详见：`helloagents-v8-develop/SKILL.md`、`state.md`、`commands.md`。

## 4. 多代理职责边界

- 这一层只需记住三件事：主代理负责裁决与收口，只读代理负责收敛与审查，写入代理只按 `write_packet` 落地。
- `owner=default` 的任务不外发；共享状态源、测试、验收与知识库同步只允许主代理串行执行。
- 详细到每个角色的输入/输出、禁止事项与 lane / writer / prototype 边界，统一以 `multi_agent.md` 与 `collaboration-blueprint.md` 为准。

## 5. 核心门禁

- 阅读这份说明时，只需要记住：未冻结关键契约、未通过阶段门禁、未完成主代理收口，就不能宣称“已完成交付”。
- 具体到 `fe-be-contract`、`owner-matrix`、`execution-packets`、`L2/L3`、`parallel_ready`、`@final_confirm`、接口知识库同步与 `--require-finalized` 的逐条规则，统一以 `package.md`、`state.md` 与 `helloagents-v8-develop/SKILL.md` 为准。
- 本文不再复制完整阻断清单，避免与执行真相源双重维护。

### 5.1 条件增强轨道：`document-link-matrix`

- `document-link-matrix` 不是默认 17 轨硬门禁，但命中复杂度信号后必须补齐。
- 触发条件、最少动作与接入要求统一以 `package.md` 的“4.1 条件增强轨道：`document-link-matrix`”为准。
- 本文只保留一条使用提醒：若方案包新增真相源、执行入口、DB 实物入口，或依赖传播显著复杂化，应优先检查是否需要补这条增强轨道。

## 6. 关键真相源

建议优先阅读：
- `SKILL.md`
- `package.md`
- `multi_agent.md`
- `collaboration-blueprint.md`
- `helloagents-v8-evaluate/SKILL.md`
- `helloagents-v8-analyze/SKILL.md`
- `helloagents-v8-design/SKILL.md`
- `helloagents-v8-develop/SKILL.md`

## 7. 输出物关系

- 这部分的核心记忆点只有三条：`tracks/*` 是真相源，`outputs/*` 是阅读/执行视图，`issues/*.csv` 是表格化执行视图。
- 具体到 `outputs/task.md` 的编号展开、`validate_package.py` 的输出层次、`interface_matrix / task_headings` 的切换条件，以及 `TASK_MASTER / CSV_MASTER` 的状态同步规则，统一以 `package.md`、`state.md` 与 `commands.md` 为准。
- 本文只保留使用层摘要：默认先维护 `tracks/*` 与 `outputs/task.md`，需要分派、筛选、跨会话续接时再导出并消费 `issues/*.csv`；准备宣称“已完成交付”前再执行 `validate_package.py --require-finalized`。

## 8. 推荐使用方式

最常见的完整路径是：
- `evaluate`：判断是否进入方案 C
- `analyze`：收敛真相源、影响面与风险
- `design`：完成阶段 A，按需完成阶段 B，并生成 outputs
- `develop`：完成阶段 C 与阶段 D

## 9. 说明

- 本文档是“人类可读的最终说明”，方便交接、培训、审查与后续维护。
- 本文档不直接改变技能行为。
- 若本文档与脚本或 `SKILL.md` 冲突，应以 `SKILL.md`、`package.md`、`multi_agent.md`、`collaboration-blueprint.md` 与 `../scripts/*` 为准。
