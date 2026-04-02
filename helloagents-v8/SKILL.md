---
name: helloagents-v8
description: 文档先行 + 阶段化执行视图 + 原型按需确认 + 渐进式披露 + 接口级任务拆分 + 多代理正式代码并行开发闭环 + 内置 CSV 执行模式。Use when 需要用 `plan_v2` 方案包先冻结产品/交互/接口/测试，并把任务逐步下沉到“单接口单任务 + 请求/响应字段冻结 + 证据回链”；默认走 `TASK_MASTER`，需要表格化推进时可切到 `CSV_MASTER` 并使用 HelloAgents_v8 自带 CSV 执行脚本完成单条 issue 协调、memories 生成、commit message 生成与状态回写。
metadata:
  skill-version: "8.3.0"
  short-description: 方案C：文档先行 + 反西瓜六步门禁 + 原型按需放行 + 正式代码并行开发闭环
  based_on:
    - HelloAgents_v8
  compatibility: breaking-change
  multi_agent: true
---

# HelloAgents_v8 - 方案 C：文档先行 + 阶段化执行视图 + 原型按需确认 + 正式代码并行开发闭环

> 目标：把“先写代码再补文档”的经验流，升级为“先形成完整方案包；先冻结产品/研发/测试文档；创建方案包时先确认是否设置原型；若设置原型，则先完成原型需求澄清、交互设计、原型交付与放行；随后再并行实现正式代码，并由主代理统一联调、测试与验收”的标准工程流。
>
> 默认主线：`plan_v2` + 17 条冻结 tracks（含高保真原型交付轨道与 execution-packets 执行任务轨道）+ `outputs/{why,how,task}` + `scope_packet/review_packet/write_packet` 三类正式交接包；新建 v2 方案包默认写入 `@progressive_disclosure=ENABLED`、`@granularity_level=L0`、`@task_api_granularity=INTERFACE`、`@field_freeze_mode=REQUEST_RESPONSE`、`@score_refine_mode=ENABLED`、`@parallel_unit=INTERFACE`、`@parallel_ready=FALSE`、`@interface_id_strategy=METHOD_PATH`、`@field_id_strategy=INTERFACE_DIRECTION_PATH`。其中 `outputs/task.md` 默认输出阶段化执行视图：需要原型时为“阶段 A：需求澄清、文档先行与方案冻结 → 阶段 B：原型专项澄清/冻结/放行 → 阶段 C：正式并行开发 → 阶段 D：跨角色 UAT、Release Gate 与主代理收口”，不需要原型时裁剪为“阶段 A：需求澄清、文档先行与方案冻结 → 阶段 B：正式并行开发 → 阶段 C：跨角色 UAT、Release Gate 与主代理收口”；仅当需求用户在创建方案包时显式选择 `--acceptance-mode CODE_QUALITY_ONLY`，收口阶段才切换为“代码质量验收与主代理收口（线上联调后置）”：需要原型时对应阶段 D，不需要原型时对应裁剪后的阶段 C。`CODE_QUALITY_ONLY` 只改变收口标题与证据要求，不豁免验收阶段本身：`Release Gate`、`validate_package.py --require-finalized` 与“是否允许宣称已完成交付”的最终裁决仍然保留；允许后置的是线上联调 / 跨角色 UAT 的真实执行证据，但必须在 `release-gate.md` 中显式登记“后置原因、补验计划、责任人/触发条件”，不得静默省略。`harden_package.py` 在接口模式下会优先从 `backend / frontend / integration` 的接口级矩阵生成“单接口单任务”节点，仅在接口矩阵不可用时回退 `execution-packets/*.md`；`validate_package.py` 会输出 `progressive_contract` 覆盖率指标；`helloagents_plan_to_issues_csv.mjs` 会在 `task_headings / interface_matrix` 双模式之间自动切换。
>
> 反西瓜固定顺序（强制）：`Pre-mortem → DoD 冻结 → 契约/追溯矩阵 → 跨角色 UAT → Release Gate → Blameless Postmortem`。凡是进入方案 C 的功能点，默认都要沿这 6 步冻结、执行、回写；不得只做“提交成功”式局部通过。阶段 A/B 负责前 3 步冻结，阶段 C/D 负责后 3 步执行与收口；无原型阶段别名与执行状态相关口径统一以 `references/state.md` 的“统一执行口径（SSOT）”章节为准。

## 统一仲裁规则（强制）

- 需求/契约仲裁：涉及“应该怎么做、字段/流程/验收口径应如何冻结”时，真相源优先级固定为：用户指令 > 已冻结方案包/知识库/契约文档 > 代码与测试现状 > 通用经验。
- 执行现状仲裁：涉及“系统现在实际上怎么运行、当前代码真实行为是什么、知识库应如何同步现状”时，代码与测试是执行事实；若与已冻结文档冲突，必须标记为“文档/实现漂移”，不得静默按任一侧覆盖另一侧。
- 审计输出仲裁：若 `ha_reviewer` 审查对象属于提示词、技能、MCP 配置、agents 配置、hooks 或 memory 文件，并因此切换到 `hello-auditkit`，则以 `hello-auditkit` 的审计报告结构为唯一主输出；`ha_reviewer` 的固定字段只可作为附加摘要，不得覆盖或截断审计报告。
- 验收例外仲裁：`CODE_QUALITY_ONLY` 不是“跳过验收”，而是“允许把线上联调/跨角色 UAT 真实执行后置，并以显式计划替代当轮实跑证据”；`Release Gate`、`finalized` 门禁与最终放行结论仍必须保留。
- 状态主源仲裁：`task / CSV` 的主源模式以 `references/state.md` 的“统一执行口径（SSOT）”章节为唯一权威；本文“task / CSV 状态同步”章节仅保留最小摘要与跳转，避免多处重复维护；阶段子技能若未复述，默认引用 `references/state.md`，不再各自扩展一套状态主源口径。

## 输出约束（默认）

- 用户可见回复默认优先给“可执行摘要 + 下一步动作/验证方式”，建议控制在 **30 行以内**。
- 需要长文（报告/方案/文档/代码）时：先输出目录/大纲并征求继续；若已确定要写入文件，则优先把正文写入文件而不是在对话中刷屏。

## 何时使用

- 需要做新功能、模块开发、跨端联调、跨模块改造、复杂缺陷修复。
- 需要先冻结产品范围、业务流程、交互流程、接口契约、测试方案；创建方案包时必须先确认一次是否设置原型，若设置高保真原型，则先完成原型需求澄清、交互设计、交付与放行，再让前后端并行落地正式代码。
- 需要多代理分工：主代理负责编排、裁决、验收、测试；子代理负责只读收敛、风险审查、文档补齐或受控写入。
- 需要把过程沉淀为可复用方案包，而不是只留下零散聊天记录。

## 何时不使用

- 单点文案微调。
- 纯只读调研，不进入正式开发。
- 单文件、小范围、无接口变更的 tweak 类任务。
- 用户明确要求跳过文档先行，仅做紧急修复。

## 核心原则

1. 文档先行：没有冻结方案包，不进入正式写码。
2. 契约先行：产品文档必须显式引用业务流程图与前端交互流程；前后端都以对接文档为真相源，禁止各自猜字段、猜流程。
3. 终端用户可见面契约先行：对终端用户可见的表单、筛选、列表、详情、审批、绑定、配置、标签、提示文案、导出字段，凡是关联实体、外键、稳定 ID、内部编码（如 `*Id`、`*Ids`、`*Code`、`*Uuid`）默认都不得以裸技术形态输入或直出；必须先在方案包中明确为 `select / autocomplete / people-picker / tree-select / cascader / date-picker` 等业务选择器，或映射成业务可理解展示字段，并写清展示字段、候选数据源、提交字段、隐藏上下文、空态/异常态。只有技术排障视图、扫码录入、业务天然编码录入等已在方案包中显式说明的场景允许例外。
4. 受众判定先行：方案包生成后，必须先判定 `@audience_scope = END_USER / TECHNICAL / MIXED / UNKNOWN`；`END_USER` 与 `MIXED` 强制执行终端用户可见面门禁，`TECHNICAL` 允许保留技术字段但必须写清角色边界，`UNKNOWN` 必须继续追问，不得 finalized。
5. 原型按需：创建方案包时必须先追问并确认一次“是否设置原型”；若设置高保真原型，必须继续澄清交付物类型、框架同步策略、原型源码工程目录与交付物导出目录，并完成原型交互设计、原型交付与专项评审放行；其中 `VUE / REACT + SYNC_WITH_PROJECT` 视为面向复用的框架适配原型，`HTML` 视为高保真演示原型且复用性弱于前两者；未澄清完或未放行前，禁止进入正式开发。
6. 并行受控：正式写入并行只建立在 owner matrix 与对应 `execution-packets/*.md` 之上；`outputs/task.md` 的任务节点仍应优先按接口级矩阵裁剪，仅在接口矩阵无有效行时回退 `execution-packets` 视图，避免同文件冲突或误发包。
7. 主代理收口：只有主代理能签发写入、合入补丁、执行测试、做最终裁决。
8. 输出闭环：设计、实现、测试、验收过程必须回写到方案包与知识库。
9. 回链可追溯：命中 `document-link-matrix` 触发条件时，必须补 `tracks/implementation/document-link-matrix.md`；触发条件与接入要求的完整定义统一以 `references/package.md` 为准。
10. 反西瓜六步固定顺序：所有方案 C 功能点都必须按本文开头所述“反西瓜固定顺序”推进；完整解释与阶段映射统一以 `references/package.md` 为准。
11. 功能点五字段强制冻结：每个功能点至少补齐 `谁发起 / 谁可见 / 谁处理 / 数据从哪来 / 证据怎么留`；正式收口位置统一以 `tracks/integration/fe-be-contract.md#功能点五字段闭环卡（强制）` 与 `references/package.md` 为准。
12. 执行状态与交付门禁分离：`outputs/task.md` 记录功能点/工作包/证据项的执行状态，`tracks/acceptance/release-gate.md` 记录放行结论；`release-gate` 未通过只表示“不得宣称已完成交付”，不表示已完成的实现项不能在 `outputs/task.md` 中标记为 `[√]`。
13. `outputs/task.md` 的结构与状态分离：任务结构、编号、Refs 由 `harden_package.py` 基于 `tracks/*` 生成；主代理只允许回写 checkbox 状态与必要短说明。重新执行 harden 时，必须尽量保留已存在的 checkbox 状态，禁止把已完成项批量打回 `[ ]`。
14. 状态回写及时且保守：主代理每完成一批实现、测试或知识库同步后，都要立即回写 `outputs/task.md`；实现已完成且有代码/文档真相源支撑的条目标 `[√]`，缺证据或未闭环的验收/门禁项保持 `[ ]`，失败项标 `[X]`，条件分支项标 `[-]`。
15. 渐进门禁兼容：`@user_input_contract_gate` 作为历史字段名对新建方案包默认开启；历史方案包若 manifest 未声明该元信息，则 `validate_package.py --require-finalized` 跳过此门禁，只给出提示。历史方案包需要渐进启用时，必须显式补开关，并同时补 `@audience_scope`。
16. 端别集合页展示契约先行：凡是页面存在集合页（表格/列表/卡片列表等），方案包必须按端别（PC管理端/移动管理端/PC用户端/移动用户端；不存在则标 `[-]`）分别冻结：展示字段、数据来源、权限可见、状态口径、动作承载方式（行内/工具栏/溢出菜单/滑动/底部弹层等）与可测证据（截图+接口返回/日志）。门禁正文不规定具体 UI 模式，但动作承载策略必须被明确且可复测。
17. 跨角色闭环契约先行：凡是业务链路跨越提交人/审核人/处理人/接收人/抄送对象等两种及以上角色，必须在 `fe-be-contract` 与测试文档中冻结“角色 → 入口页面 → 可见记录 → 动作 → 状态流转 → 回显/通知”矩阵；未明确矩阵，不得 finalized。
18. 回归账号证据可复现：凡是测试步骤依赖临时账号、临时密码、环境变量口令、验证码替代策略，必须在 `test-procedure` 或证据索引中记录“账号、角色、来源、是否脱敏、如何复用”；禁止只记录用户名不记录口令来源，导致后续无法回归。
19. 逐功能四矩阵开工门禁：需求确认后必须生成并持续收口 `backend/api-spec`（接口/字段矩阵）+ `frontend/implementation`（交互矩阵）+ `integration/fe-be-contract`（总矩阵）+ `test/test-cases`（测试矩阵）；在进入正式开工前，上述矩阵不得保留 `[?]` / `[待补充]`。

## 渐进式披露（v8.3 已落地）

- `manifest.md` 默认从 `ENABLED + L0 + INTERFACE` 起步：先冻结骨架，再冻结接口，再冻结字段，最后冻结证据与放行回链。
- `L0` 表示方案包已具备最细骨架但允许空位；`L1` 强制接口注册；`L2` 强制请求/响应/前端字段冻结；`L3` 强制测试证据与 `release-gate` 回链。
- `parallel_ready=TRUE` 不是随意声明；只有接口注册、任务节点映射、字段冻结都完成后才应切换。
- `outputs/task.md` 在接口模式下会优先按 `interface_id` 生成任务节点，并在 `tracks/implementation/write-packets.md` 中维护自动任务回链索引，便于跨会话续接。
- `validate_package.py` 除 `stage_scores`、`stage_gate.start_gate`（兼容别名：顶层 `start_gate`）与 `final_gate` 外，还会输出 `progressive_contract.interface_registry_coverage / field_registry_coverage / task_node_coverage / parallel_ready_coverage`。
- `helloagents_plan_to_issues_csv.mjs` 会先读取 `manifest.md`：当启用接口模式且 `tracks/integration/fe-be-contract.md` 存在有效接口级四链路矩阵时，导出 `interface_matrix`；否则回退到旧的 `task_headings` 模式。

## task / CSV 状态同步（本轮已落地）

- 新建 v2 方案包默认写入：`@status_sync_mode=TASK_MASTER`、`@status_sync_enabled=FALSE`、`@status_sync_conflict_policy=report-and-stop`、`@status_sync_backwrite_release_gate=FALSE`、`@task_node_id_strategy=TRACE_INTERFACE_NUMBER`、`@csv_row_binding_mode=STRICT`。
- 执行口径的唯一真相源统一收敛到 `references/state.md` 的“统一执行口径（SSOT）”章节：包含无原型阶段别名、`@status_sync_mode` 合法枚举、`@status_sync_backwrite_release_gate` 当前语义，以及 `ledger` 预留模式解释。
- 此处只保留最小摘要：默认 `TASK_MASTER` 下 `outputs/task.md` 是当前状态主源；显式进入 `CSV_MASTER` 时，master issues CSV 才成为当前执行会话的状态主源；`LEDGER_MASTER` 仍仅预留。
- `sync_task_and_csv_status.py` 仍是唯一受控同步入口；当前输入契约面向已生成 `outputs/task.md` 的 v2 方案包，`csv -> release-gate` 当前仅允许 `--dry-run`，共享状态源仍只允许主代理串行回写。
- `harden_package.py` 会给 `outputs/task.md` 的最小任务节点写入稳定 `task_node_id`（`<!-- HA_TASK_NODE_ID: ... -->`），导出台账时也会保留 `task_node_id / traceId / interface_id / evidence_id / release_gate_refs` 等回链字段。

## CSV 执行模式（已内收）

- `HelloAgents_v8` 现在就是唯一主技能；CSV 执行模式不再依赖外置技能名或外部 prompt 才能成立。
- 单条 issue 协调入口：`scripts/csv_exec/execute_issue_from_csv.py` / `.mjs`
- memories 生成：`scripts/csv_exec/kb_memory_from_csv.py` / `.mjs`
- commit message 生成：`scripts/csv_exec/commit_message_from_csv.py` / `.mjs`
- 推荐顺序：选行 → 实现 → 验证 → memories → commit message → `csv -> task` 同步；`csv -> release-gate` 仍仅限 dry-run。
- `~exec --mode csv` 只是 CSV 模式的主叙事入口；真正的共享状态源回写仍必须走 `sync_task_and_csv_status.py`。

## 默认方案包结构（方案 C）

- `manifest.md`
- `tracks/product/prd.md`
- `tracks/product/business-flow.mmd`
- `tracks/ux/interaction-flow.mmd`
- `tracks/frontend/implementation-and-interaction.md`
- `tracks/backend/api-spec.md`
- `tracks/integration/fe-be-contract.md`
- `tracks/ui/prototype-spec.md`
- `tracks/ui/prototype-delivery.md`
- `tracks/test/test-cases.md`
- `tracks/test/test-procedure.md`
- `tracks/implementation/write-packets.md`
- `（按需增强）tracks/implementation/document-link-matrix.md`
- `tracks/implementation/execution-packets/backend.md`
- `tracks/implementation/execution-packets/frontend.md`
- `tracks/implementation/execution-packets/prototype-frontend.md`
- `tracks/implementation/execution-packets/default.md`
- `tracks/implementation/owner-matrix.md`
- `tracks/acceptance/release-gate.md`
- `outputs/why.md`
- `outputs/how.md`
- `outputs/task.md`

## 什么是“方案 C 17 轨道硬门禁”

- `方案 C` 是 HelloAgents_v8 内部约定的默认方案包结构与工作流，不是外部通用术语。
- `17 轨道` 指上面列出的 17 个 `tracks/*` 真相源文件；它们分别承载产品、流程、前端、后端、联调、原型、测试、实现分工与验收门禁。
- `硬门禁` 指 `scripts/validate_package.py` 会把这 17 个文件当作必需项校验；缺任意一个都会判定方案包结构不合法，而不是仅给 warning。
- `仅加门禁不改名` 指技能只检查这些固定路径是否存在且可用，不会自动帮你改文件名、迁移旧结构或猜测替代文件。
- 其中 `tracks/implementation/write-packets.md` 只做索引说明；正式 `write_packet` 的执行任务真相源仍是 `tracks/implementation/execution-packets/*.md`，而 `outputs/task.md` 的任务节点生成在接口模式下会优先读取 backend / frontend / integration 的接口级矩阵，仅在接口矩阵无有效行时回退到 execution-packets。
- `tracks/implementation/document-link-matrix.md` 不属于默认 17 轨硬门禁；它是“条件增强轨道”，只在命中触发条件时要求补齐。
- 因此，把技能放到新环境时，只要连同 `SKILL.md`、`references/package.md`、`scripts/validate_package.py` 一起带上，代理就能从真相源中知道“方案 C 17 轨道硬门禁”具体指什么；如果只复制零散提示词，则无法可靠还原这套约定。

## 条件增强轨道：`document-link-matrix`

- 目标：为新增真相源建立“主链接入 + 依赖传播 + 变更影响面”的统一登记页，避免文档已创建但未接入方案包主链。
- 典型落点：`tracks/implementation/document-link-matrix.md`。
- 触发条件、接入要求与阻断语义的完整定义统一以 `references/package.md` 的“4.1 条件增强轨道：`document-link-matrix`”为准；本文只保留最小摘要，避免再次复制一整套规则。
- 最小摘要：命中“新增 Track / DB 实物入口 / 执行入口 / 多层新增真相源”任一情况时，需生成或更新该文档，并至少接入 `outputs/how.md` 与 `tracks/implementation/write-packets.md`；若直接影响执行顺序或门禁判断，再补到 `outputs/task.md`。
- 模板入口：`helloagents-v8-templates/planv2-track-implementation-document-link-matrix-template.md`。

## 交接包

- `scope_packet`：默认用于 `ha_explorer_* / ha_product / ha_ui_designer / ha_docs_writer` 等只读收敛角色，负责范围收敛、补齐事实与定位证据锚点。
- `review_packet`：默认用于 `ha_reviewer / ha_test_engineer / ha_prototype_reviewer`，负责风险审查、测试守门与放行评估。
- `write_packet`：通用交接概念；在 v2 结构中落地为 `tracks/implementation/execution-packets/*.md` 内的执行包，只能在 owner 已冻结且实现边界已明确时签发；多代理场景下仅允许签发给 `ha_writer_* / ha_lane_* / ha_prototype_writer`，以及 owner=`default` 的主代理串行任务。

## 多代理分工

- `default`：调度中心 + 裁决中心；统一定稿、签发、验收、测试、提交、知识库同步，并串行维护方案包 / 知识库 / 共享 SSOT。
- `ha_explorer_fast / ha_explorer_deep`：只读探索，收敛入口、引用分布、关键链路与证据锚点。
- `ha_product`：补齐产品目标、业务规则、功能预期与验收口径。
- `ha_ui_designer`：补齐交互流程、原型规范、高保真原型交付轨道、页面状态、关键文案、受众判定与界面分层、字段录入方式矩阵、终端用户可见面矩阵与前端实现要点。
- `ha_docs_writer`：补齐前端实现文档、后端接口文档、前后端对接文档，负责研发文档收口草案，并明确“展示字段 / 提交字段 / 隐藏技术字段 / 技术入口例外边界”口径。
- `ha_test_engineer`：补齐测试用例、测试步骤、回归范围与发布门禁建议。
- `ha_prototype_reviewer`：只读审查高保真原型的可实现性、保真度、框架同步、交付完整性与放行风险。
- `ha_reviewer`：只读审查安全、正确性、回归、可维护性，并补齐风险裁决、契约缺口与 release gate。
- `ha_writer_backend / ha_writer_frontend / ha_lane_backend / ha_lane_frontend`：子代理正式代码唯一写入执行者；只能按主代理签发的 `write_packet` 落地正式代码。
- `ha_prototype_writer`：原型轨道唯一写入执行者；只处理 owner=`prototype_frontend` 的原型源码工程目录与导出物。
- `monitor`：长任务等待/轮询/盯盘，只输出进度摘要。

## 工作流

1. `evaluate`：基于用户输入做复杂度、风险、是否进入方案 C 的判断。
2. `analyze`：收敛真相源、现状、影响面与不确定点。
3. `design`：创建并冻结方案包，补齐 17 条 tracks（含 `execution-packets/` 目录下 4 条执行包轨道），并完成阶段 A（需求澄清、文档先行与方案冻结）；若需要高保真原型，则继续在本阶段完成阶段 B（原型专项澄清/冻结/放行），随后生成 `outputs/*`。
4. `develop`：在阶段 A/B 放行后，由主代理按 `owner-matrix + execution-packets + interface matrices` 进入剩余正式执行阶段；若需要高保真原型，则承接阶段 C（正式并行开发）与阶段 D（跨角色 UAT → Release Gate → Blameless Postmortem + 主代理收口）；若不需要原型，则对应裁剪后的阶段 B（正式并行开发）与阶段 C（跨角色 UAT、Release Gate 与主代理收口）。
5. develop 收尾后执行归档：把方案包迁移到 `history/`，保留可追溯证据链；这不是独立阶段，也不额外扩展新的命令入口。

## 快速入口

- 总导航：`references/index.md`
- 方案包结构与门禁：`references/package.md`
- 维护者资料入口：`references/maintenance/README.md`
- 多代理角色与并行策略：`references/multi_agent.md`
- 阶段说明：`helloagents-v8-evaluate/SKILL.md`、`helloagents-v8-analyze/SKILL.md`、`helloagents-v8-design/SKILL.md`、`helloagents-v8-develop/SKILL.md`、`helloagents-v8-tweak/SKILL.md`
- Codex 配置示例（宿主适配，同级目录）：`../helloagents-v8-codex-adapter/examples/codex-config-multi-agent.example.toml`、`../helloagents-v8-codex-adapter/examples/user-config.toml.helloagents_v8.template.toml`、`../helloagents-v8-codex-adapter/examples/agents/*.toml`
- Codex 安装/升级（宿主适配，同级目录）：`../helloagents-v8-codex-adapter/scripts/install_helloagents_v8.py`、`../helloagents-v8-codex-adapter/scripts/install_helloagents_v8.ps1`、`../helloagents-v8-codex-adapter/scripts/install_helloagents_v8.cmd`（会同步最新执行任务口径到 `config.toml` 与 agents 配置）

## 交付门禁

- 未冻结 `tracks/integration/fe-be-contract.md`，不得开始前后端并行开发。
- 未冻结 `tracks/ui/prototype-delivery.md` 中的原型判定与交付路径，或原型仍未完成专项评审放行时，禁止进入正式开发。
- 未冻结 `tracks/implementation/owner-matrix.md` 与 `tracks/implementation/execution-packets/*.md`，不得签发写入任务。
- 未冻结 `tracks/test/test-cases.md` 与 `tracks/test/test-procedure.md`，不得宣称“测试已规划”。
- 未在 `manifest.md` 中明确 `@audience_scope`，或仍保留 `UNKNOWN`，不得宣称方案包已 finalized。
- 未在 `tracks/frontend/implementation-and-interaction.md`、`tracks/backend/api-spec.md`、`tracks/integration/fe-be-contract.md` 中明确终端用户可见面契约（受众判定与界面分层 / 字段录入方式矩阵 / 终端用户可见面矩阵 / 用户可见面契约 / 表单字段映射冻结 / 展示字段映射冻结），不得宣称方案包已 finalized。
- 若存在集合页（表格/列表/卡片列表等），但未按端别（PC管理端/移动管理端/PC用户端/移动用户端）冻结展示字段、数据来源、权限可见、状态口径、动作承载方式与可测证据，不得宣称方案包已 finalized。
- 跨角色业务若未在 `tracks/integration/fe-be-contract.md`、`tracks/test/test-cases.md`、`tracks/test/test-procedure.md` 中冻结闭环矩阵（角色、入口、可见记录、动作、状态回显、通知回显），不得宣称方案包已 finalized。
- 未在 `tracks/product/prd.md` 中冻结 `Pre-mortem（预演失败）`，不得宣称方案包已 finalized。
- 未在 `tracks/integration/fe-be-contract.md` 中冻结“功能点五字段闭环卡（强制）”与“需求 / 契约 / 测试 / 证据追溯矩阵”，不得宣称方案包已 finalized。
- 未在 `tracks/frontend/implementation-and-interaction.md`、`tracks/backend/api-spec.md`、`tracks/integration/fe-be-contract.md`、`tracks/test/test-cases.md` 冻结逐功能矩阵（交互 / 接口字段 / 总矩阵 / 测试矩阵），不得进入正式开工。
- 未在 `tracks/implementation/execution-packets/*.md` 中冻结功能点或步骤级 DoD，且 DoD 无 `traceId/evidenceId` 或等价证据锚点，不得进入正式开发。
- 未在 `tracks/test/test-cases.md`、`tracks/test/test-procedure.md` 中冻结跨角色 UAT 用例/步骤，不得宣称“已具备真实验收路径”。
- 测试步骤若依赖临时账号/密码/口令来源，但未记录可复现证据（账号、角色、口令来源、是否脱敏、复用方式），不得宣称方案包已 finalized。
- 命中事故阈值、门禁阻断、线上回退、重大返工或用户拒收后，若未补 `Blameless Postmortem` 触发与回流记录，不得宣称“问题已闭环”。
- `release-gate` 未通过时，禁止宣称“已完成交付”，但不得据此拒绝更新 `outputs/task.md` 中已完成的实现项、文档同步项与已落证据项。
- 主代理在宣称“已完成交付”前，必须确认 `tracks/acceptance/release-gate.md` 的固定顺序门禁不存在 `[ ]/[?]/[X]`，且包含已完成的“放行结论”条目。
- 未通过 `tracks/acceptance/release-gate.md` 与 `validate_package.py --require-finalized`，不得宣称“已完成交付”。

## 安全与护栏

- 真相源优先：需求/契约判断时遵循“用户指令 > 已冻结文档/契约 > 代码与测试 > 通用经验”；执行现状/同步判断时以代码与测试现状为执行事实，并把文档冲突显式标记为漂移。
- 单点 tweak 自动升级：一旦涉及接口、业务流程、关键状态、跨端对接，或高保真原型需求未判定/需要单独原型工程，就回到方案 C。
- 子代理禁止直接协商；所有流转必须先回主代理再重新封包。
- 构建、测试、回归命令只允许主代理串行执行。

## 验证建议

- `python scripts/create_package.py --help`
- 延后线上联调示例：`python scripts/create_package.py feature-demo --acceptance-mode CODE_QUALITY_ONLY --prototype-intent NOT_REQUIRED`
- 独立原型工程示例：`python scripts/create_package.py feature-demo --prototype-intent REQUIRED --prototype-delivery VUE --prototype-framework-sync SYNC_WITH_PROJECT --prototype-framework-name "当前项目 Vue 框架" --prototype-workspace-dir deliverables/prototype/vue-app --prototype-output-dir deliverables/prototype/export`
- 复用现有前端工程示例：`python scripts/create_package.py feature-demo --prototype-intent REQUIRED --prototype-delivery VUE --prototype-framework-sync SYNC_WITH_PROJECT --prototype-framework-name "SecuritySystemVue（Vue 2 + Element UI）" --prototype-workspace-dir F:/repo/SecuritySystemVue --prototype-output-dir F:/repo/SecuritySystemVue/src/views/modules/security-*`
- 若原型直接落在现有前端工程：`prototype_workspace_dir` 必须填写具体工程根目录；`prototype_output_dir` 可以填写页面范围路径并带 `*`，脚本会按范围记录，不会直接创建 `*` 目录。
- `python scripts/harden_package.py --help`
- 接口模式新包示例：`python scripts/create_package.py feature-demo --progressive-disclosure ENABLED --granularity-level L0 --task-api-granularity INTERFACE --prototype-intent NOT_REQUIRED`
- `python scripts/validate_package.py --help`（输出 `stage_scores` 用于阶段成熟度解释，`final_gate` 仍是唯一最终放行门禁；同时会输出 `progressive_contract` 覆盖率指标）
- 若本次改动涉及 `scripts/execution_ssot_text.py`、`scripts/create_package.py`、`scripts/harden_package.py`、`helloagents-v8-templates/planv2-output-task-template.md` 等共享执行口径文件，追加执行 `python scripts/check_shared_replacement_consistency.py`，确认 `REQUIRED / NOT_REQUIRED × STANDARD / CODE_QUALITY_ONLY` 四种组合的阶段标题、执行门禁与验收文案保持一致。
- `python scripts/export_plan_to_issues_csv.py --help`
- `node scripts/helloagents_plan_to_issues_csv.mjs --help`（接口模式下自动优先导出 `interface_matrix`，否则回退 `task_headings`）
- `python scripts/list_packages.py --help`
- 核对 `../helloagents-v8-codex-adapter/examples/agents/*.toml` 是否与当前 tracks 输出口径一致（Codex 宿主适配）。
