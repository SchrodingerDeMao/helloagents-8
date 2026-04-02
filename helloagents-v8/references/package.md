# 方案包生命周期（HelloAgents_v8 / 方案 C）

## 1. 路径规范

- v1 兼容目录：`helloagents/plan/YYYYMMDDHHMM_<feature>/`
- v2 默认目录：`helloagents/plan_v2/YYYYMMDDHHMM_<feature>/`
- 历史归档：
  - `helloagents/history/YYYY-MM/YYYYMMDDHHMM_<feature>/`
  - `helloagents/history/YYYY-MM/v2_YYYYMMDDHHMM_<feature>/`

## 2. v2 默认结构（方案 C）

```text
manifest.md
tracks/
  product/
    prd.md
    business-flow.mmd
  ux/
    interaction-flow.mmd
  frontend/
    implementation-and-interaction.md
  backend/
    api-spec.md
  integration/
    fe-be-contract.md
  ui/
    prototype-spec.md
    prototype-delivery.md
    prototype-assets/
  test/
    test-cases.md
    test-procedure.md
  implementation/
    write-packets.md
    execution-packets/
      backend.md
      frontend.md
      prototype-frontend.md
      default.md
    owner-matrix.md
    document-link-matrix.md（按需增强，不属于 17 轨硬门禁）
  acceptance/
    release-gate.md
deliverables/
  prototype/（按需创建：原型工程与导出目录）
outputs/
  why.md
  how.md
  task.md
```

## 2.1 manifest 渐进门禁开关

- `@audience_scope`：声明当前方案包主受众，允许值为 `END_USER / TECHNICAL / MIXED / UNKNOWN`。
- 新建 v2 方案包：`create_package.py` 默认写入 `UNKNOWN`，要求在 evaluate / design 阶段继续收口；`UNKNOWN` 不得进入 finalized。
- `@user_input_contract_gate`：历史字段名保留，当前控制“终端用户可见面契约”门禁是否生效。
- 新建 v2 方案包：`create_package.py` 默认写入 `ENABLED`，因此默认启用该门禁。
- 历史 v2 方案包：若 manifest 中没有该元信息，`validate_package.py --require-finalized` 会跳过该门禁，仅给出提示；需要渐进启用时，在 `manifest.md` 手工补：
  - `> **@audience_scope:** END_USER（面向普通业务用户）`
  - `> **@user_input_contract_gate:** ENABLED（启用终端用户可见面契约门禁，历史字段名保留）`
- 如需临时关闭，也可显式写为：
  - `> **@user_input_contract_gate:** DISABLED（禁用终端用户可见面契约门禁，历史字段名保留）`

## 2.2 渐进式披露与接口级粒度（当前契约）

- `@progressive_disclosure`：`ENABLED / DISABLED`，用于启用“功能骨架 -> 接口注册 -> 字段冻结 -> 证据放行”的渐进式披露模型。
- `@granularity_level`：`L0 / L1 / L2 / L3`，分别对应功能骨架、接口注册、字段契约、证据与放行冻结。
- `@task_api_granularity`：`FEATURE / INTERFACE`，决定 `harden_package.py` 生成 `outputs/task.md` 时优先按功能点还是按接口拆分。
- `@field_freeze_mode`：`NONE / REQUEST_RESPONSE`，控制是否要求请求/响应字段冻结表进入门禁。
- `@score_refine_mode`：`ENABLED / DISABLED`，控制评分结果是否额外输出可执行补齐清单。
- `@parallel_unit`：`FEATURE / INTERFACE`，用于声明多代理并行开发的最小执行单元。
- `@parallel_ready`：`TRUE / FALSE`，仅当所有变更接口达到 `L2` 且回链矩阵完整时才允许切为 `TRUE`。
- `@interface_id_strategy`：默认 `METHOD_PATH`，用于声明 `interface_id` 的生成规则。
- `@field_id_strategy`：默认 `INTERFACE_DIRECTION_PATH`，用于声明 `field_id` 的生成规则。
- 新建 v2 方案包默认启用渐进式披露；旧包若未声明上述字段，则保持旧逻辑兼容。

### 2.2.1 当前脚本默认值（已落地）

- `create_package.py` 新建 v2 方案包时，默认写入：
  - `@progressive_disclosure=ENABLED`
  - `@granularity_level=L0`
  - `@task_api_granularity=INTERFACE`
  - `@field_freeze_mode=REQUEST_RESPONSE`
  - `@score_refine_mode=ENABLED`
  - `@parallel_unit=INTERFACE`
  - `@parallel_ready=FALSE`
  - `@interface_id_strategy=METHOD_PATH`
  - `@field_id_strategy=INTERFACE_DIRECTION_PATH`
- 这组默认值表示：新包会先生成最细骨架，但不会伪造真实接口字段；后续靠评分与补证逐轮补细。

### 2.2.2 当前脚本联动行为（已落地）

- `harden_package.py`：当 `@progressive_disclosure=ENABLED` 且 `@task_api_granularity=INTERFACE` 时，会优先读取：
  - `tracks/backend/api-spec.md#接口级功能点任务矩阵（单接口单任务，强制）`
  - `tracks/frontend/implementation-and-interaction.md#接口级前端联调任务矩阵（用于任务细分）`
  - `tracks/integration/fe-be-contract.md#接口级四链路矩阵（traceId -> interfaceId -> caseId -> evidenceId）`
- 若上述接口矩阵不存在有效行，`harden_package.py` 才回退到 `tracks/implementation/execution-packets/*.md` 的旧执行包展开模式。
- `tracks/implementation/write-packets.md` 的自动任务回链索引现在会同时登记接口级任务与 execution-packet 任务，便于跨会话续接。
- `validate_package.py` 会额外输出 `progressive_contract`，当前固定包含：`interface_registry_coverage`、`field_registry_coverage`、`task_node_coverage`、`parallel_ready_coverage`。
- `helloagents_plan_to_issues_csv.mjs` / `export_plan_to_issues_csv.py` 会先读取 `manifest.md`：接口模式且存在有效接口级四链路行时，导出 `interface_matrix`；否则回退 `task_headings`。

## 3. 什么是“方案 C 17 轨道硬门禁”

- `方案 C`：指 HelloAgents_v8 默认采用的 v2 方案包结构与执行流程，即先冻结 `tracks/*` 真相源，再生成 `outputs/*`，最后进入 develop / history。
- `17 轨道`：指本文件下面列出的 17 个 `tracks/*` 固定路径；它们不是示例名，而是当前技能的标准文件名清单。
- `硬门禁`：指 `../scripts/validate_package.py` 会把这 17 个路径作为硬必需项校验；缺任意一个都会 hard fail，而不是仅提示 warning。
- `条件增强轨道`：指不进入 17 轨硬门禁、但在命中特定复杂度信号时必须创建并维护的增强文档；当前标准增强轨道为 `tracks/implementation/document-link-matrix.md`。
- `仅加门禁不改名`：指校验脚本只负责检查路径与结构是否符合约定，不会自动改名、重命名旧文件或从别名文件推断替代关系。
- 其中 `tracks/implementation/write-packets.md` 负责承载“执行索引说明 + 自动任务回链索引”，真正的执行任务真相源仍是 `tracks/implementation/execution-packets/*.md`；`write-packets.md` 中的 `HA_AUTO` 区块由脚本维护，人工禁止手改。
- 迁移到新环境时，只要完整携带技能目录中的 `SKILL.md`、`package.md`、`../scripts/validate_package.py` 与模板/脚本，新环境就能理解这套门禁；若只复制一句“方案 C 17 轨道硬门禁”，则不足以自解释。

## 4. 17 条冻结 tracks 的职责

- `tracks/product/prd.md`：功能目标、范围、角色、成功指标、预期结果；必须显式引用 `business-flow.mmd` 与 `interaction-flow.mmd`。
- `tracks/product/business-flow.mmd`：业务流程图。
- `tracks/ux/interaction-flow.mmd`：页面与操作流。
- `tracks/frontend/implementation-and-interaction.md`：前端实现与交互说明；必须包含“受众判定与界面分层 / 字段录入方式矩阵 / 终端用户可见面矩阵 / 技术字段隐藏策略 / 逐功能交互矩阵（开工必备）”，明确终端用户看到什么、技术角色看到什么、如何选择、真正提交什么。
- `tracks/backend/api-spec.md`：后端接口、字段、鉴权、异常、幂等规范；必须包含“用户可见面契约”（兼容旧标题“用户输入契约”）与“逐功能接口/字段矩阵（开工必备）”，明确哪些字段允许直输、哪些字段只能通过选择器提交 key/id、哪些字段只用于展示、哪些字段仅作隐藏上下文。
- `tracks/integration/fe-be-contract.md`：前后端最终对接口径；必须显式引用前端实现文档与后端接口文档，并冻结“表单字段映射 + 展示字段映射”（展示字段 / 提交字段 / 隐藏技术字段 / 技术角色例外）与“逐功能接口/字段/交互/测试总矩阵（开工必备）”。
- `tracks/ui/prototype-spec.md`：原型、控件、状态、视觉说明。
- `tracks/ui/prototype-delivery.md`：创建方案包时是否设置高保真原型，以及在设置原型后对应的交付物类型、框架同步策略、原型源码工程目录与交付物导出目录；若复用现有前端工程，原型源码工程目录填写具体工程根目录，原型交付物导出目录可填写页面范围路径（如 `src/views/modules/security-*`）。
- `tracks/test/test-cases.md`：测试用例与“逐功能测试矩阵（开工必备）”。
- `tracks/test/test-procedure.md`：测试步骤、联调与回归流程；必须显式引用测试用例与 `tracks/acceptance/release-gate.md`（Release Gate 与主代理收口门禁）。
- `tracks/implementation/write-packets.md`：执行任务索引、续接导航与自动任务回链索引文件；不承载人工维护的具体执行任务，但会由 `harden_package.py` 自动写入 `task_id ↔ packet/source` 机读索引。
- `tracks/implementation/execution-packets/backend.md`、`frontend.md`、`prototype-frontend.md`、`default.md`：主代理签发给 writer/lane/原型写入者的正式执行任务真相源（用于承载 `write_packet` 的明细）；其中 `owner=default` 的执行项由主代理串行执行。
- `tracks/implementation/owner-matrix.md`：文件所有权与并行边界（含原型工程如 `prototype_frontend` 时由 `ha_prototype_writer` 独占的目录边界）。
- `tracks/acceptance/release-gate.md`：风险、阻断、验收结果、放行结论；必须按固定顺序编写：`Pre-mortem → DoD 冻结 → 契约 / 追溯矩阵 → 跨角色 UAT → Release Gate → Blameless Postmortem`，并按需补“终端用户可见面门禁”“接口与知识库门禁”。

## 4.1 条件增强轨道：`document-link-matrix`

`tracks/implementation/document-link-matrix.md` 用于把方案包内新增的真相源、执行入口、数据库实物入口、知识库同步点串成一张“文档依赖图 + 变更影响面表”，解决“文档补齐了，但后续不知道改哪里会连锁影响”的问题。

### 触发条件（满足其一即可）

- 相比默认 17 轨，新增了任意 Track 文档，或新增 DDL/SQL、runbook、执行入口、DB 实物目录等新的方案包真相源。
- 同一需求同时涉及产品、接口、数据模型、执行包、跨角色 UAT / Release Gate 中的 4 个及以上轨道。
- 用户明确要求补“文档回链矩阵”“文档依赖图”“变更影响面表”或类似追溯能力。
- 方案包将作为多人并行执行、后续交接或长期维护基线，需要明确变更传播边界。

### 接入要求

- 必须回链到 `outputs/how.md`，说明哪些阶段/任务依赖该矩阵。
- 必须回链到 `tracks/implementation/write-packets.md`，说明执行前先看哪些真相源。
- 若矩阵承载了门禁传播关系或跨阶段阻断条件，建议同步回链到 `outputs/task.md`。
- `validate_package.py` 对前两项按阻断项处理；缺任一显式回链时，不得宣称方案包已 finalized。
- 模板入口固定为 `../helloagents-v8-templates/planv2-track-implementation-document-link-matrix-template.md`。
- 若希望建包时直接生成该轨道，可使用 `scripts/create_package.py --include-document-link-matrix`。

## 5. outputs 生成规则

- `tracks/*` 是真相源。
- `outputs/why.md`、`outputs/how.md` 是只读链接视图；`outputs/task.md` 是“生成骨架 + 主代理回写执行状态”的混合执行视图。
- `@final_confirm` 的执行门禁读取点在 `outputs/why.md`；且必须与 `manifest.md` 中的对应声明保持一致，不一致视为未 finalized。
- `outputs/task.md` 只允许手工更新 checkbox 执行状态与必要的短执行说明；结构、编号、Refs 仍由 `../scripts/harden_package.py` 维护。
- 如需调整事实性口径，必须先改 `tracks/*` 再执行 `../scripts/harden_package.py`；重新 harden 时应保留 `outputs/task.md` 已有 checkbox 状态（按 `task_id + checklist 文本` 匹配）。
- 当 `tracks/ui/prototype-delivery.md` 判定 `prototype_intent=REQUIRED` 时，`outputs/task.md` 必须呈现“阶段 A：需求澄清、文档先行与方案冻结 → 阶段 B：原型专项澄清/冻结/放行 → 阶段 C：正式并行开发 → 阶段 D：跨角色 UAT、Release Gate 与主代理收口”；`NOT_REQUIRED` 时应裁剪为“阶段 A：需求澄清、文档先行与方案冻结 → 阶段 B：正式并行开发 → 阶段 C：跨角色 UAT、Release Gate 与主代理收口”，不得生成空的原型阶段。
- 无原型阶段别名与状态主源模式统一以 `state.md` 的“统一执行口径（SSOT）”章节为准；本节只保留方案包视角的最小摘要，避免再次复制完整别名/枚举口径。
- `outputs/task.md` 中的正式后端/正式前端任务，必须优先按 `tracks/backend/api-spec.md`、`tracks/frontend/implementation-and-interaction.md`、`tracks/integration/fe-be-contract.md` 的接口级矩阵自动裁剪；仅在接口矩阵无有效行时回退到 `tracks/implementation/execution-packets/*.md`。若真相源仍不足以判断，则生成“补齐 owner / execution-packets”阻断任务，而不是脑补 FE/BE 固定任务。
- `execution-packets/*.md` 若补了 `步骤级 DoD 与证据`、`页面级实施清单`、`子任务清单` 或 `推荐实施顺序`，`harden_package.py` 会继续把它们展开成 `3.2.1.x / 3.3.1.x` 这类可续接功能点子任务；若执行包只保留单行字段，则任务视图只能生成 WP 级粗粒度任务。
- 对所有由 execution packet 展开的任务，`harden_package.py` 会同步维护 `outputs/task.md` 中的 `Refs` 与 `tracks/implementation/write-packets.md` 中的自动任务回链索引；`validate_package.py` 会校验 `task_id / title / track_path / source_section` 的一致性，确保后续新方案包默认支持跨会话续接。
- `outputs/task.md` 的验收与测试细项必须按 `### <编号> <标题>` 展开：`test-cases` 默认展开为 `3.1.3.x.x`；`release-gate` 默认按分组展开为 `3.1.2.x`，最细测试用例标题下固定保留“执行记录 / 证据留存 / 失败回溯”三条标准执行正文。
- 若希望 `outputs/task.md` 自动生成更细粒度的验收/测试子任务，`tracks/acceptance/release-gate.md` 与 `tracks/test/test-cases.md` 应优先采用 `## 分组标题 + - [ ] checklist` 结构；若使用表格、段落或纯说明性列表，`harden_package.py` 通常只能生成较粗粒度任务。
- `release-gate` 如需按“每条门禁一个独立子任务”展开，可在 `manifest.md` 中设置 `> **@task_release_gate_granularity:** ITEMIZED（逐条生成门禁任务）`；未设置或非法值时默认按 `GROUPED（按分组生成门禁任务）` 处理。

## 6. 进入开发的前置门禁

以下条件必须同时满足：

- `tracks/integration/fe-be-contract.md` 已冻结。
- `tracks/ui/prototype-delivery.md` 已冻结；若需要高保真原型，则原型源码工程目录与交付物导出目录已就绪，且原型交付物已在 design 阶段完成。
- `tracks/implementation/owner-matrix.md` 已冻结，且 `prototype_frontend` 已显式绑定到 `ha_prototype_writer`（如适用）。
- `tracks/implementation/write-packets.md` 已冻结，并已生成自动任务回链索引；`tracks/implementation/execution-packets/*.md` 已冻结；原型执行包已显式标注 `consumer_role=ha_prototype_writer` 并在进入 develop 前完成（如适用）。
- `tracks/test/test-cases.md` 与 `tracks/test/test-procedure.md` 已冻结。
- 逐功能四矩阵已收口：`frontend` 交互矩阵、`backend` 接口/字段矩阵、`integration` 总矩阵、`test-cases` 测试矩阵均无 `[?]`/`[待补充]`，且 traceId 覆盖一致。
- `../scripts/validate_package.py` 已通过结构与 `start_gate` 校验；`--require-finalized` 只在最终宣称“已完成交付”前执行。

## 7. 多代理与 tracks 的映射

- `ha_product` → `tracks/product/prd.md`、`tracks/product/business-flow.mmd`
- `ha_ui_designer` → `tracks/ux/interaction-flow.mmd`、`tracks/ui/prototype-spec.md`、`tracks/ui/prototype-delivery.md`
- `ha_docs_writer` → `tracks/frontend/implementation-and-interaction.md`、`tracks/backend/api-spec.md`、`tracks/integration/fe-be-contract.md`
- `ha_test_engineer` → `tracks/test/test-cases.md`、`tracks/test/test-procedure.md`、`tracks/acceptance/release-gate.md`
- `ha_prototype_reviewer` → `tracks/ui/prototype-delivery.md`、`tracks/acceptance/release-gate.md` 中的原型专项阻断与放行建议
- `ha_reviewer` → 通用风险裁决、契约缺口、release gate 审查结论（默认消费 `review_packet`，不默认消费 `scope_packet`）
- `default` → 负责把只读建议定稿到所有 tracks，并串行维护方案包 / 知识库 / 共享 SSOT，执行 `harden/validate`
- `ha_writer_backend / ha_writer_frontend / ha_lane_backend / ha_lane_frontend` → 只消费正式代码相关 `execution-packets`
- `ha_prototype_writer` → 只消费 owner=`prototype_frontend` 的 `tracks/implementation/execution-packets/prototype-frontend.md`

## 8. 生命周期

1. `create_package.py` 创建 v2 方案包。
2. 设计阶段补齐并冻结 17 条 tracks（含 execution-packets 目录下的 4 条执行包轨道）。
3. `harden_package.py` 生成 `outputs/*`。
4. `validate_package.py` 校验结构与阶段门禁；最终交付前再执行 `validate_package.py --require-finalized`。
5. 在原型轨道完成冻结与评审后，`develop` 阶段按“接口级矩阵优先、`execution-packets/*.md` 回退”的规则并行实现正式代码。
6. 主代理收口、测试、同步知识库。
7. 迁移到 `history/`。

## 9. 迁移与安全口径

- `migrate_package.py` 仍需要 `--dry-run`、`--backup`、`--yes` 等安全门禁。
- `outputs/task.md` 仍是方案包内的人类主执行视图；进入 `CSV_MASTER` 后，master issues CSV 可成为**当前执行会话**的状态主源，但不替代 `tracks/*` 真相源。
- 若涉及接口变化，必须同步 `helloagents/wiki/api.md` 与 `helloagents/CHANGELOG.md`。
- 若命中门禁阻断 / 线上回退 / 用户拒收 / 重大返工，必须补 `helloagents/wiki/memories/...` 与 `helloagents/wiki/memories/index.md`，并在 `Blameless Postmortem` / `release-gate` 中留回链。

## 9.1 遗留方案处理

- “遗留方案”指仍停留在 `plan_v2/` 或兼容 `plan/` 下、尚未进入 `history/` 归档目录，但已经确认 `completed` / `skipped` 或需要主代理集中清理的方案包。
- 推荐顺序：先用 `../scripts/list_packages.py` 枚举当前活跃方案包，再由主代理人工确认哪些方案满足清理条件；确认后统一使用 `../scripts/migrate_package.py` 迁移到 `history/YYYY-MM/`，不要直接删除目录。
- 若脚本不可用且用户已明确授权“允许无脚本降级/允许手工流程”，手动清理流程统一以 `references/rules/noscript.md#7. 手动迁移方案包（替代 migrate_package.py）` 为准；至少要同步更新任务状态、归档目录与 `history/index.md`。
- `~clean` 只负责“识别并归档可清理方案包”，不改变 `tracks/*` 事实口径，也不替代 `release-gate` 的最终放行裁决。

## 10. 状态约定

- `[ ]` 待执行
- `[√]` 已完成
- `[X]` 执行失败
- `[-]` 跳过
- `[?]` 待确认

### 10.1 执行状态与交付门禁（强制）

- `outputs/task.md` 是默认 `TASK_MASTER` 模式下的当前任务执行视图与状态主源；进入 `CSV_MASTER` 后，指定 master issues CSV 会成为**当前执行会话**的状态主源，但 `outputs/task.md` 仍是方案包内的人类执行视图。
- `tracks/acceptance/release-gate.md` 是交付放行真相源，负责记录联调 / 提测 / 发布是否 `GO/NO-GO`。
- 当 `outputs/task.md` 与 `release-gate.md` 不一致时，以 `release-gate.md` 作为“能否宣称交付完成”的唯一门禁真相源。
- `release-gate` 未通过，只能说明“不得宣称已完成交付”，不能据此拒绝把已经完成的实现项回写为 `[√]`。
- 已完成且有代码/文档真相源支撑的实现项，应及时标记为 `[√]`；仍缺证据的验收/门禁项保持 `[ ]`。
- 条件分支项（如“若失败…”“若后续新增…”）在主路径完成后应优先标记为 `[-]`，避免污染待办统计。
- 最终验收顺序固定为：先完成 `跨角色 UAT` 并回写 `test-procedure.md` / 证据索引，再更新 `release-gate.md` 的真实执行结果与放行结论，必要时补 `Blameless Postmortem` 回流记录，随后执行 `validate_package.py --require-finalized`，最后按需执行 `harden_package.py` 或 `sync_task_and_csv_status.py` 同步 `outputs/task.md` 视图。

### 10.2 task / CSV 状态同步（v8.3 状态同步升级）

- 新建 v2 包默认写入：`@status_sync_mode=TASK_MASTER`、`@status_sync_enabled=FALSE`、`@status_sync_conflict_policy=report-and-stop`、`@status_sync_backwrite_release_gate=FALSE`、`@task_node_id_strategy=TRACE_INTERFACE_NUMBER`、`@csv_row_binding_mode=STRICT`。
- 与状态同步相关的完整口径（合法枚举、`ledger` 预留语义、`release-gate` 回写字段当前含义）统一以 `state.md` 的“统一执行口径（SSOT）”章节为准；本节只保留已落地行为摘要。
- `harden_package.py` 会给 `outputs/task.md` 的最小任务节点补 `task_node_id`，并在重跑时优先按 `task_node_id` 保留状态；`tracks/implementation/write-packets.md` 的自动回链索引也会同步带出 `task_node_id`。
- `helloagents_plan_to_issues_csv.mjs` 导出的 master CSV 会额外包含：`task_node_id`、`traceId`、`interface_id`、`evidence_id`、`release_gate_refs`、`task_status_snapshot`、同步模式快照与同步批次字段。
- `sync_task_and_csv_status.py` 负责显式同步：支持 `task -> csv`、`csv -> task`、`csv -> release-gate --dry-run`；不做隐式监听，不做自由双绑。当前输入契约仅面向 v2 方案包的 `outputs/task.md`，legacy `plan/*` 需先迁移。
- 共享状态源只允许主代理串行写回：`outputs/task.md`、master issues CSV、`tracks/acceptance/release-gate.md` 都不得交给 lane / writer 子代理直接维护。
- `csv -> release-gate` 当前仅允许 `--dry-run`；若缺 `evidence_id` 或 `release_gate_refs`，脚本必须报冲突并阻断真实写回。
- `report-and-stop` 仅把“终态相反 / 缺主键 / 结构漂移 / 映射缺失”等视为必须停下来的冲突；普通的单向推进差异记录为 `changes`，供主代理审阅。
- `task` 视图中的 `[X]` 仍表示“执行失败”；由于 CSV 的 `dev_state` 当前只有 `未开始 / 进行中 / 已完成` 三态，脚本会把 `[X]` 受控投影为 `dev_state=进行中`，并同时写入 `task_status_snapshot=[X]` 与 `notes.blocked_reason=task_execution_failed` 保留失败语义，`csv -> task` 时再按快照/notes 还原为 `[X]`。

### 10.3 CSV 执行模式（已内收）

- `HelloAgents_v8` 已内置 CSV 执行闭环：`../scripts/csv_exec/execute_issue_from_csv.py` / `../scripts/csv_exec/execute_issue_from_csv.mjs`、`kb_memory_from_csv.*`、`commit_message_from_csv.*`。
- 在 `CSV_MASTER` 下，推荐顺序是：选择 issue → 实现与验证 → 写回 CSV 状态 → 生成 memories → 生成 commit message → `csv -> task` 同步。
- `sync_task_and_csv_status.py` 仍是唯一共享状态源同步入口；`execute_issue_from_csv.*` 只负责单条 issue 协调与辅助产物生成。
- `LEDGER_MASTER` 当前仅预留说明，不纳入真实回写链路。

## 11. 推荐实践

- 复杂任务默认走 v2，不再新增 v1 风格方案包。
- 小 tweak 可跳过完整 v2，但一旦出现接口/流程/跨端变化，立即升级到 v2。
- 所有实现前细节，优先沉淀到 tracks，而不是散落在聊天回复里。
