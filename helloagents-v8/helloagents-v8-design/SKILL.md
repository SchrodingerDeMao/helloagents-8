---
name: helloagents-v8-design
description: 方案设计阶段：创建并冻结方案 C 方案包，并完成阶段 A/B 的前置收口。Use when 需要先确认是否设置原型，再产出产品/流程/交互/接口/测试/验收等 tracks，并生成 `outputs/why|how|task` 作为后续开发输入；若 `prototype_intent=NOT_REQUIRED`，则完整口径中的阶段 C/D 分别映射为裁剪视图中的阶段 B/C。
---

# 方案设计（Design）

> 阶段别名与状态主源：统一以 `../references/state.md` 的“统一执行口径（SSOT）”章节为准。此处只保留最小摘要：若 `prototype_intent=NOT_REQUIRED`，完整口径中的“阶段 C / 阶段 D”应按裁剪视图理解为“阶段 B / 阶段 C”。

## 目标

- 把用户需求收口为“可执行、可验证、可并行实现”的方案包。
- 在代码落地前完成阶段 A（需求澄清、文档先行与方案冻结）：先完成通用需求澄清，再冻结产品文档、前后端对接文档、测试文档与发布门禁。
- 在阶段 A 内先冻结反西瓜 3 个前置步骤：`Pre-mortem`、`DoD 冻结`、`契约/追溯矩阵`；不得把这些前置拖到 develop 阶段补救。
- 若在创建方案包时确认设置原型，则继续在 design 阶段完成阶段 B（原型专项澄清/冻结/放行）：冻结原型 UI 与高保真原型交付轨道。

## 默认产物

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

## 按需增强产物

- `tracks/implementation/document-link-matrix.md`：用于记录新增真相源文档 / DB 实物入口的主链接入、依赖传播与变更影响面。
- `document-link-matrix` 的触发条件与完整定义统一以 `../SKILL.md` 的“条件增强轨道”章节为准；本节只保留 design 阶段的执行摘要，避免多处重复维护。
- 若命中“新增 Track / DB 实物入口 / 执行入口 / 两层及以上新增真相源”任一条件，design 阶段就要生成或补齐该文档，不要等到 develop 阶段再补救。

## 进入条件

- `evaluate` 已确认：不是纯 tweak，或者用户明确要求走完整方案 C。
- `analyze` 已给出最小必要真相源、影响面与未确认项。

## 执行步骤

1. 阶段 A 前置：先确认是否设置原型
   - 创建方案包时，必须先追问并确认一次是否设置高保真原型。
   - 若 `evaluate` 已明确标记“当前阻塞，但允许继续进入 design(draft)”，则允许临时以 `prototype_intent=UNKNOWN` 创建 draft 方案包，用于承载待确认清单；该例外只用于 draft，不得据此 finalized，也不得进入 `develop`。
   - 若不设置原型，则后续 `outputs/task.md` 应裁剪为“阶段 A：需求澄清、文档先行与方案冻结 → 阶段 B：正式并行开发 → 阶段 C：跨角色 UAT、Release Gate 与主代理收口”。
   - 若设置原型，则必须继续澄清到以下前置都不再阻塞：交付物类型、是否与当前项目框架同步、原型源码工程目录、原型交付物导出目录。
   - 若使用 Vue/React 原型，必须明确框架信息；若要求同步当前项目框架，必须以项目真相源为准。
   - 若原型直接复用现有前端工程：原型源码工程目录必须填写具体工程根目录；原型交付物导出目录可以填写具体目录，也可以填写页面范围路径（如 `src/views/modules/security-*`）。

2. 创建方案包骨架
   - 优先用 `../scripts/create_package.py` 创建 `helloagents/plan_v2/<timestamp>_<feature>/`。
   - 默认类型使用 `implementation`。
   - 创建方案包时同步写入“是否设置原型”的判定与 `@audience_scope`；若当前只能先创建包、尚未判定受众，则允许暂写 `UNKNOWN`，但 design 阶段必须继续收口，不得带着 `UNKNOWN` finalized。
   - 若当前只能先创建 draft 包、原型判定仍为 `UNKNOWN`，必须在 `tracks/ui/prototype-delivery.md` 与 `tracks/acceptance/release-gate.md` 中显式登记阻塞项、待补证据与责任人；在原型判定收口前，不得宣称方案冻结完成。
   - 创建方案包时同步写入“是否设置原型”的判定；若设置高保真原型，则继续传入原型参数并生成独立原型工程骨架。
   - 若检测到 `prototype_workspace_dir` 指向现有前端工程，脚本只记录工程与输出范围，不自动向现有工程写入原型骨架文件；后续由 `ha_prototype_writer` 或主代理按原型执行包正式落地。

3. 完成阶段 A：冻结“产品与用户视角”
   - `tracks/product/prd.md`：目标、范围、角色、场景、非目标、验收，以及显式引用业务流程图与前端交互流程。
   - `tracks/product/prd.md` 必须新增 `## Pre-mortem（预演失败）`：至少写清失败场景、触发信号、预防动作、责任人。
   - `tracks/product/prd.md` 必须新增 `## 功能点闭环卡片（五字段）`：至少对每个功能点写清 `谁发起 / 谁可见 / 谁处理 / 数据从哪来 / 证据怎么留`，允许先写产品口径，后续以 integration 口径收口。
   - `tracks/product/business-flow.mmd`：业务流程图。
   - `tracks/ux/interaction-flow.mmd`：前端交互流程。
   - `tracks/ui/prototype-spec.md`：原型、页面状态、视觉与关键控件说明；若页面存在关联对象选择，必须明确使用 `picker/select/autocomplete/tree-select` 等业务选择器，而不是裸技术字段输入。
   - `tracks/ui/prototype-delivery.md`：高保真原型是否必需、交付物类型、框架同步策略、原型源码工程目录、原型交付物导出目录。

4. 完成阶段 A：先冻结“受众判定”
   - 先在 `manifest.md` 明确 `@audience_scope = END_USER / TECHNICAL / MIXED / UNKNOWN`。
   - 若是 `END_USER`，后续所有终端用户可见面都必须按业务语义冻结，禁止技术字段裸露。
   - 若是 `TECHNICAL`，必须写清适用角色、访问边界与为什么允许技术字段直显。
   - 若是 `MIXED`，必须拆清业务入口与技术入口的页面/路由/区域边界；禁止把两种口径混在同一套默认展示里。
   - 若仍为 `UNKNOWN`，必须继续追问，不得进入 finalized。

5. 完成阶段 A：冻结“研发契约视角”
   - `tracks/frontend/implementation-and-interaction.md`：前端页面结构、交互、组件拆分、状态流，以及“受众判定与界面分层 / 字段录入方式矩阵 / 终端用户可见面矩阵 / 技术字段隐藏策略 / 功能点闭环卡对齐 / 逐功能交互矩阵（开工必备）”。
   - `tracks/backend/api-spec.md`：接口、字段、状态、鉴权、幂等、异常返回，以及“用户可见面契约 / 功能点闭环卡对齐 / 逐功能接口/字段矩阵（开工必备）”（哪些字段允许终端用户直接输入、哪些字段只能通过选择器提交 key/id、哪些字段只用于展示、哪些字段仅作隐藏上下文）。
   - `tracks/integration/fe-be-contract.md`：以前端实现文档 + 后端接口文档为上游真相源，冻结最终对接口径、字段映射、联调约束，并补“表单字段映射冻结 + 展示字段映射冻结”（展示字段 / 提交字段 / 隐藏上下文 / 技术角色例外）；同时必须新增 `## 功能点五字段闭环卡（强制）`、`## 需求 / 契约 / 测试 / 证据追溯矩阵` 与 `## 逐功能接口/字段/交互/测试总矩阵（开工必备）` 作为回链 SSOT。
   - `tracks/implementation/execution-packets/*.md`：必须为功能点或步骤补齐 DoD，并至少保留 `traceId / evidenceId` 或等价证据锚点。

5.1 完成阶段 A：按“需求确认后立即生成、再渐进式补齐”的节奏冻结逐功能矩阵
   - 一旦需求范围确认，立刻在 `frontend / backend / integration / test-cases` 4 份 track 中生成矩阵骨架，不要等到 develop 阶段再补。
   - 可以先写骨架，但只要还存在 `[待补充] / [?] / 草案`，就只能继续收口文档，不能宣称“可正式开工”。
   - `validate_package.py` 会按矩阵表格逐行校验 `traceId` 覆盖与单元格完整度；任何功能点缺接口、字段、交互或测试列，都会阻断开工门禁。

6. 完成阶段 A：冻结“测试与验收视角”
   - `tracks/test/test-cases.md`：测试用例，以及功能点五字段核验、逐功能测试矩阵（开工必备）、跨角色 UAT、列表契约、测试凭据专项用例。
   - `tracks/test/test-procedure.md`：测试步骤、联调顺序、回归范围，以及跨角色 UAT 执行步骤、Blameless Postmortem 触发与回流。
   - `tracks/acceptance/release-gate.md`：风险、阻断、放行条件、验收结果模板；必须按固定顺序冻结 `Pre-mortem 门禁 → DoD 冻结门禁 → 契约 / 追溯矩阵门禁 → 跨角色 UAT 门禁 → Release Gate 放行门禁 → 复盘门禁（Blameless Postmortem）`；若 `audience_scope = END_USER / MIXED`，还必须包含“终端用户可见面门禁”。

7. 完成阶段 A / B 的实现前输入
   - `tracks/implementation/owner-matrix.md`：文件/模块所有权、串行资源、并行边界。
   - `tracks/implementation/write-packets.md`：仅做执行任务索引与说明，不再承载具体执行任务。
   - `tracks/implementation/execution-packets/backend.md`、`frontend.md`、`prototype-frontend.md`、`default.md`：按 owner 维护具体执行任务明细（用于承载 `write_packet`）；`harden_package.py` 会优先从 `backend / frontend / integration` 三份接口级矩阵拆分正式任务，仅在接口矩阵无有效行时回退到这些 `execution-packets/*.md`。
   - 若命中文档回链矩阵触发条件，则使用 `planv2-track-implementation-document-link-matrix-template.md` 新建或补齐 `tracks/implementation/document-link-matrix.md`，并至少写清：主链接入、依赖传播、变更影响面、需要同步的真相源。
   - 若需要高保真原型，则继续完成阶段 B：原型澄清、原型工程/导出物落地、专项评审放行。
   - 若原型复用现有前端工程，必须在 `owner-matrix` 与 `execution-packets/*` 中显式写清“原型页面目录 / 正式接口适配目录 / 禁止混写范围”，避免原型与正式前端同时改同一文件。

8. 固化执行视图
   - 运行 `../scripts/harden_package.py` 生成 `outputs/why.md`、`outputs/how.md`、`outputs/task.md`。
   - 运行 `../scripts/validate_package.py` 做结构、`stage_gate.start_gate` 与阶段门禁校验；兼容别名为顶层 `start_gate`；`--require-finalized` 只用于最终宣称“已完成交付”前的收口校验。
   - 若本次改动涉及 `../scripts/execution_ssot_text.py`、`../scripts/create_package.py`、`../scripts/harden_package.py`、`../helloagents-v8-templates/planv2-output-task-template.md` 等共享执行口径文件，追加执行 `../scripts/check_shared_replacement_consistency.py`，避免阶段标题、执行门禁与验收文案在 create/harden 两条链路间再次漂移。
   - 确认 `outputs/task.md` 已生成统一的阶段化执行视图：需要原型时为 A/B/C/D，不需要原型时为 A/B/C。
   - 若希望 `outputs/task.md` 在验收/测试部分自动展开为更细粒度子任务，应在 `tracks/acceptance/release-gate.md` 与 `tracks/test/test-cases.md` 中优先使用 `## 分组标题 + - [ ] checklist` 结构；若使用表格或段落，生成结果通常会更粗。
   - `test-cases` 默认展开到单条用例级；`release-gate` 默认按固定顺序展开到分组级：`Pre-mortem → DoD 冻结 → 契约 / 追溯矩阵 → 跨角色 UAT → Release Gate → Blameless Postmortem`（若命中 `audience_scope = END_USER / MIXED`，还会补“终端用户可见面门禁”；接口变更场景仍需补“接口与知识库门禁”）。若需要“每条门禁一个独立子任务”，请在 `manifest.md` 中设置 `@task_release_gate_granularity=ITEMIZED` 后再执行 `harden_package.py`。

## 多代理建议

- `ha_product`：补齐 `tracks/product/prd.md`、`tracks/product/business-flow.mmd` 与验收口径。
- `ha_ui_designer`：补齐 `tracks/ux/interaction-flow.mmd`、`tracks/ui/prototype-spec.md`、`tracks/ui/prototype-delivery.md` 与前端实现要点。
- `ha_docs_writer`：补齐 `tracks/frontend/implementation-and-interaction.md`、`tracks/backend/api-spec.md`、`tracks/integration/fe-be-contract.md`，并显式写出受众判定、字段录入方式矩阵、终端用户可见面矩阵、用户可见面契约、表单字段映射冻结与展示字段映射冻结。
- `ha_test_engineer`：补齐 `tracks/test/test-cases.md`、`tracks/test/test-procedure.md` 与发布门禁草案。
- `ha_prototype_reviewer`：复核 `tracks/ui/prototype-spec.md` / `tracks/ui/prototype-delivery.md` 的可实现性、框架同步策略、交付完整性，并把原型专项阻断项补进 `tracks/acceptance/release-gate.md`。
- `ha_reviewer`：补齐通用风险、契约缺口，并提前把非原型专项阻断项写进 `tracks/acceptance/release-gate.md`。
- `ha_prototype_writer`：仅在原型轨道已冻结后，按 `prototype-frontend` 执行包落地独立原型工程与导出物；这仍属于 design 阶段交付，不属于正式前端代码开发。
- `default`：把子代理的结构化建议定稿到前端、后端、对接、原型与测试 tracks。

## 强制门禁

- 任一事实性字段（接口、字段、权限、状态、文件路径）没有真相源时，必须标记为 `[?] 待确认`，不得脑补。
- 没有 `tracks/integration/fe-be-contract.md`，不得允许前后端各自并行开工。
- 若 `manifest.md` 中 `@audience_scope` 缺失或仍为 `UNKNOWN`，不得 finalized。
- 若 `manifest.md` 中 `@prototype_intent` 仍为 `UNKNOWN`，只允许保留 draft 状态；不得 finalized，不得进入 `develop`。
- 若任一 `END_USER / MIXED` 入口仍以 `*Id/*Ids/*Code/*Uuid` 这类技术字段裸露为输入、筛选、列表、详情或提示文案方案，且未在方案包中给出业务合理性说明与替代控件/展示映射，不得 finalized。
- `tracks/ui/prototype-delivery.md` 仍存在待澄清项、交付物类型未定、原型源码工程目录/交付物导出目录未定时，不得开始实现。
- 若需要高保真原型，则原型交付物未落地、`ha_prototype_reviewer` 未给出可进入正式开发的结论前，不得进入 `develop`。
- 没有 `tracks/implementation/owner-matrix.md` 与 `tracks/implementation/execution-packets/*.md`，不得签发写入。
- `tracks/frontend/implementation-and-interaction.md` 缺“受众判定与界面分层 / 字段录入方式矩阵 / 终端用户可见面矩阵”、`tracks/backend/api-spec.md` 缺“用户可见面契约”、`tracks/integration/fe-be-contract.md` 缺“表单字段映射冻结 / 展示字段映射冻结”时，不得宣称方案包已 fully finalized。
- `tracks/product/prd.md` 缺 `Pre-mortem（预演失败）` 或 `功能点闭环卡片（五字段）` 时，不得宣称方案包已 fully finalized。
- `tracks/integration/fe-be-contract.md` 缺 `功能点五字段闭环卡（强制）` 或 `需求 / 契约 / 测试 / 证据追溯矩阵` 时，不得宣称方案包已 fully finalized。
- `tracks/frontend/implementation-and-interaction.md` 缺 `逐功能交互矩阵（开工必备）`、`tracks/backend/api-spec.md` 缺 `逐功能接口/字段矩阵（开工必备）`、`tracks/integration/fe-be-contract.md` 缺 `逐功能接口/字段/交互/测试总矩阵（开工必备）`、`tracks/test/test-cases.md` 缺 `逐功能测试矩阵（开工必备）` 时，不得进入开工前放行。
- 上述逐功能矩阵任一仍残留 `[待补充]` / `[?]` / “草案”，或存在空单元格时，不得宣称“可以正式开工”。
- `tracks/test/test-cases.md` 缺 `功能点五字段核验用例` 或 `跨角色 UAT 用例（强制）`，以及 `tracks/test/test-procedure.md` 缺 `跨角色 UAT 执行步骤` 时，不得宣称方案包已 fully finalized。
- 若命中文档回链矩阵触发条件，缺少 `tracks/implementation/document-link-matrix.md` 或未把它接入 `outputs/how.md` / `tracks/implementation/write-packets.md`，不得宣称方案包已 fully finalized。
- `outputs/why.md` 与 `outputs/how.md` 只读，不手工改；`outputs/task.md` 只允许主代理回写 checkbox 状态与必要短说明。所有事实性变更先改 `tracks/*`，再重新 `harden`。

## 完成定义

- 阶段 A 已完成：17 条 tracks 已冻结（含 `execution-packets/` 目录下 4 条执行包轨道）。
- 若需要高保真原型，阶段 B 也已完成：独立原型工程骨架与输出目录已创建，且原型交付物已落地并通过原型专项评审。
- `outputs/why|how|task` 已生成，且 `outputs/task.md` 已体现正确的阶段化执行视图。
- 若命中文档回链矩阵触发条件，`tracks/implementation/document-link-matrix.md` 已生成，并已挂入 `outputs/how.md` 与 `tracks/implementation/write-packets.md`（必要时补入 `outputs/task.md`）。
- `validate_package.py` 已通过结构与 `stage_gate.start_gate` 校验；兼容别名为顶层 `start_gate`；`--require-finalized` 留给最终交付收口前执行。
- 主代理可以直接据此进入 develop 的并行实现任务拆分：需要原型时对应阶段 C；`prototype_intent=NOT_REQUIRED` 时对应裁剪后的阶段 B。
