# 多代理（multi_agent）协作指南（HelloAgents_v7）

> 目标：把“并行信息收集/多视角审查/批量作业”与“受控写入落地”拆开管理，既吃到多代理的吞吐，又不引入写冲突与口径漂移。

## 内容一览

- 0. 协作协议 SSOT（必读）
- 1. 可用性门禁（必须先确认）
- 2. 并行分层（不要混淆）
- 3. 角色（agent roles）设计：多角色分工怎么落地
- 4. 子代理输出格式（强制口径）
- 5. 与 HelloAgents 阶段的对齐方式

## 0. 协作协议 SSOT（必读）

- 端到端协作蓝图：`references/collaboration-blueprint.md`
- 统一交接协议：`references/handoff.md`
- 统一记忆层协议：`references/memory-protocol.md`

> 本文聚焦 `multi_agent` 的并行分层与门禁；端到端链路与失败回流以协作蓝图为准。

## 1. 可用性门禁（必须先确认）

> 结论：HelloAgents_v7 默认要求 multi_agent 已启用且 roles 已配置；未满足视为环境未配置，先完成配置再进入流程。

multi_agent 属于 Codex CLI 的实验特性，需要显式启用。必须满足至少其一：

- 在 Codex CLI 用 `/experimental` 启用 **Multi-agents** 并重启
- 在 `~/.codex/config.toml`（或项目 `.codex/config.toml`）中启用：

```toml
[features]
multi_agent = true
```

并发与嵌套控制（v7 基线）：

- `agents.max_threads`：同时打开的 agent thread 上限
- `agents.max_depth = 1`：允许的嵌套深度上限（v7 以 1 作为默认/基线）

> 注意：子代理继承当前 sandbox/权限策略，但以“非交互审批”运行；需要新审批的动作会直接失败并回传给主流程。
### 1.1 默认启用策略（无需提示词）

- 只要已启用 `multi_agent` 且 roles 已配置，HelloAgents_v7 在 `evaluate/analyze/design` 阶段默认自动并行。
- explorer 的并行策略默认使用 `#3.3` 的 **slice 分片模板**，并以 `spawn_agents_on_csv` 批量扇出执行（见 `#3.4`），避免重复扫描并提供进度/ETA。
- 长任务等待/轮询默认交给 `monitor` 角色处理，主代理只接收摘要，避免主线程被等待日志污染。

### 1.2 禁用开关（用户可覆盖）

当用户显式要求“不要多代理/单代理”，或在提示词中写任一开关时，主代理必须禁用自动 spawn：

- `HA_MULTI_AGENT=off`：禁用所有子代理
- `HA_EXPLORER_SLICES=off`：仅禁用 explorer 分片
- `HA_EXPLORER_SLICES=2|4`：强制 explorer slice 数（覆盖默认自动选择）
## 2. 并行分层（不要混淆）

### 2.1 并行信息收集（只读并行，v7 默认）

适合交给子代理的任务：
- 代码库探索（入口、调用链、引用分布、证据锚点）
- 文档/配置扫描（真相源定位）
- 日志/错误信息归因
- 多视角审查（安全/质量/测试风险）
- 产品/验收/UX/UI 决策补齐（只读输出可直接粘贴段落）

子代理输出应该“短且可验证”：
- 结论（1-3 句）
- 证据锚点（文件路径/关键词/命中位置）
- 缺失/未确认清单（必要时）

### 2.2 批量作业并行（优先：spawn_agents_on_csv；不可用则回退）

对天然可拆成“同构任务”的批量执行，优先用 `spawn_agents_on_csv`：一行一个 item，统一输出结构化结果，并用进度/ETA 跟踪（见 `#3.4`）。

能力门禁（强制）：仅当你当前运行的 Codex CLI/模式实际提供 `spawn_agents_on_csv` 时才使用；若不可用/失败，必须回退为“逐个 spawn_agent + wait + 主代理汇总”的普通并行方式（不要卡死在 jobs 能力上）。
### 2.3 受控并行写入（门槛高）

允许并行写入的前提（缺一不可）：
1) 主代理已完成：上下文收敛 → 决策定稿 → 产出“写入包”
2) 不同子代理 **不写同一文件**；同一文件多处修改由主代理合并后一次写入
3) 子代理严格“只写不想”：不得补全/推理/扩范围/改口径；冲突就停止回报
4) 子代理完成后，主代理必须逐包验收（回读关键片段 + diff + 最小相关测试）
5) 测试/构建/回归命令必须只由主代理串行执行（子代理禁止跑）

默认策略：
- 写入串行是常态；并行写入只用于“明确可分割、互不冲突”的补丁落地。

### 2.4 执行顺序（DAG + 快速落地路径）

- `task.md` 的 DAG 表示依赖关系，不等于时间顺序；执行前先看 DAG。
- `快速落地路径` 是推荐主路径：优先完成最小闭环（vertical slice），避免一上来铺开全部支线导致返工。
- 子代理不应被要求“自动识别 task 并自行写入实现”：必须由主代理提供写入包，子代理严格照做。
## 3. 角色（agent roles）设计：多角色分工怎么落地

Codex 支持通过 `config.toml` 的 `[agents]` 定义角色，并在 spawn 子代理时选择对应角色（`agent_type=<name>`）。

### 3.1 内置角色（Codex）与 HelloAgents 角色映射（v7）

- Codex 内置角色：`default` / `worker` / `explorer` / `monitor`
- HelloAgents_v7 推荐角色（按四段式职责模型收口）：
  - `default`：主代理/编排者 = 调度中心 + 裁决中心（汇总、决策、下一跳分派、最终写入与验收）
  - `ha_explorer_fast`：范围收敛（快扫锚点存在性/引用分布/关键词命中）
  - `ha_explorer_deep`：范围收敛补充器（仅在主代理判定 scope 未收敛时，针对 1-2 条关键路径做深挖）
  - `ha_reviewer`：风险报告器（默认绑定 `review-general-sop`，聚焦安全/正确性/测试风险/可维护性）
  - `ha_reviewer_backend`（可选）：后端专审风险报告器（Java/泛型/类型安全/兼容性）
  - `ha_reviewer_frontend`（可选）：前端专审风险报告器（Vue 测试策略/交互可测性/前端回归风险）
  - `ha_product`：只读产品/验收决策（输出可直接粘贴段落）
  - `ha_ui_designer`：只读 UX/UI 决策（输出可直接粘贴段落）
  - `ha_docs_writer`：只读文档编排（输出可直接粘贴到 `tracks/*` 的结构化内容）
  - `ha_test_engineer`：只读测试守门（输出测试策略/回归矩阵/阻断风险建议）
  - `ha_lane_frontend` / `ha_lane_backend`：唯一写入执行者（按 lane 所有权并行实现；输出最小可合入补丁 + 证据）
  - `ha_writer_backend` / `ha_writer_frontend`：唯一写入执行者（只接收写入包）
  - `monitor`：等待/轮询/盯盘（只输出进度摘要，不写入）

> 建议：把“等待/轮询/盯盘”交给 `monitor`；把“写入”收敛到主代理或单一写入角色，避免写冲突。

### 3.1.1 主代理与子代理的通讯协议（推荐固定结构）

为了把并发收益最大化，同时避免多代理彼此打架，v7 推荐统一走“主代理下发结构化包 → 子代理回传结构化报告”的模式：

- 给 explorer 的 `scope_packet`：`scope_id`、`goal`、`scope_hint`、`keywords`、`must_find`、`must_not_do`
- 给 reviewer 的 `review_packet`：`review_id`、`goal`、`scope_files`、`focus`、`must_check`、`must_not_do`
- 给 writer/lane 的 `write_packet`：`write_id`、`target_files`、`ownership`、`expected_change`、`acceptance_criteria`、`main_owned_resources`

强制原则：
- explorer / reviewer / writer / lane 不彼此自由协商，一律通过 `default` 收口。
- `default` 独占：任务拆分、风险排序、冲突裁决、写入包签发、合入/验收/测试/提交。
- `ha_writer_* / ha_lane_*` 只在文件所有权明确后执行写入；若发现口径冲突或共享资源冲突，必须停止并回报 `default`。

### 3.2 推荐的最小角色集合（直接复制即可）

- `examples/codex-config-multi-agent.example.toml`：启用 `multi_agent` + roles 声明（含 `agents.max_depth=1` 与 `monitor`）
- `examples/agents/*.toml`：各 role 的 `config_file` 示例（只读/写入门禁/输出格式）
### 3.3 分片并行（slice）默认模板（跨项目通用，提效关键）

**核心认知：role 不是并行度。**
- role 是“子代理配置模板”（模型/只读门禁/输出格式/工具偏好）。
- 并行度取决于扇出的 item 数量：优先用 `spawn_agents_on_csv` 批量扇出 slice（见 `#3.4`）；不可用则回退为“逐个 spawn + wait”的普通并行。

#### 默认 4-slice（上限=4）

> 适用于任何项目；不依赖具体仓库目录名。优先用“目录启发 + 文件类型 glob”收敛 scope，目录不确定就用 glob 全仓兜底。

1) `BACKEND`
   - include_globs（示例）：`**/*.java;**/*.kt;**/*.go;**/*.py;**/*.cs`
   - dir_hints（示例）：`server/;backend/;api/;services/;src/main/`
2) `FRONTEND`
   - include_globs：`**/*.vue;**/*.ts;**/*.tsx;**/*.js;**/*.jsx;**/*.css;**/*.scss`
   - dir_hints：`web/;frontend/;ui/;apps/;packages/;src/`
3) `DB`
   - include_globs：`**/*.sql`
   - dir_hints：`db/;migrations/;flyway/;liquibase/;schema/`
4) `DOCS_CONFIG`
   - include_globs：`**/*.md;**/*.yml;**/*.yaml;**/*.toml;**/*.json;**/*.env*`
   - dir_hints：`docs/;.github/;deploy/;config/`
#### slice 数量选择（默认规则）

- 只做后端缺陷定位：`BACKEND`（1 个）
- 常规需求/方案包评审：`BACKEND + FRONTEND`（2 个）
- 涉及 SQL/落库/迁移：追加 `DB`（3 个）
- 涉及配置/权限点/环境差异/文档约定：追加 `DOCS_CONFIG`（4 个）

#### 输出要求（强制口径）

每个 slice item 必须输出：
- `slice_id` + 实际 scope（目录/匹配的 include_globs）
- `file:line` 证据锚点（至少 3 条）
- 缺失/未确认清单（如有）

并强制遵循子代理输出格式（见 `#4`）。
### 3.4 Agent jobs：`spawn_agents_on_csv`（可选能力，优先使用）

用途：把“同构任务”批量扇出给多子代理并行执行，并用进度/ETA 跟踪，最终导出结构化结果（CSV）。

调用参数（以公开 PR Demo 中出现的最小参数为准）：
- `csv_path`：输入 CSV 路径
- `instruction`：每个 item 的执行指令（要求输出固定结构）
- `output_csv_path`：输出 CSV 路径

建议 CSV 列（用于 slice 扫描场景）：
- `slice_id`、`scope_hint`、`include_globs`、`keywords`

`instruction` 写法要点（强制）：
- 输出中必须回显 `slice_id/scope_hint/include_globs/keywords`，保证结果可追溯。
- 只在 `scope_hint/include_globs` 范围内检索；优先 `code-index` + Desktop Commander 片段精读。
- 输出必须遵循 `#4 子代理输出格式`。

失败回退（强制）：若发现该工具在当前环境不可用或持续失败：停止重试，改用普通并行（逐个 spawn + wait），并在输出中标注“jobs 不可用，已回退”。

## 3.5 Plan B：lane 并行补丁模式（推荐加速路径）

当你希望进一步提升“实现吞吐”，但不希望把门禁后移到 commit 之后，可使用 Plan B：
- 多个 lane 子代理并行实现各自任务（以 `owner`/lane worklist 切分）
- 主代理独占：合入/验收/测试/提交/SSOT 更新

详见：`references/plan_b_lane.md`（含 owner 约定、多 CSV worklist 约定、lane roles 与失败模式对策）。

## 4. 子代理输出格式（强制口径）

为避免“上下文污染 + 口径漂移”，交接事件（见 `references/handoff.md`）只消费稳定字段：先固定**通用模板**，再允许按角色追加**例外模板**。

### 4.1 通用模板（所有角色都要有）

```text
【结论】1-3 句
【证据】<文件/路径/关键词/命中点>
【缺失/未确认】...（如有）
```

### 4.2 角色例外模板（按角色追加，不得互相冲突）

- `ha_reviewer`：允许追加 `【审查包ID】`、`【裁决建议】block|warn|pass`、`【风险】low|medium|high`、`【建议下一步】`
- `ha_reviewer_backend` / `ha_reviewer_frontend`：沿用 `ha_reviewer` 模板，并允许追加 `【适用栈】backend|frontend`
- `ha_docs_writer`：允许追加 `【可直接粘贴内容】`（仅限 `tracks/*`）
- `ha_product`：允许追加 `【可直接粘贴到 tracks/product/prd.md】`
- `ha_ui_designer`：允许追加 `【可直接粘贴到 tracks/ux/*、tracks/ui/*】`
- `ha_test_engineer`：允许追加 `【可直接粘贴到 tracks/test/test-plan.md】`、`【阻断风险】low|medium|high`
- `monitor`：允许使用进度摘要模板（保持短，避免刷屏）

当子代理执行“写入包”（`ha_writer_backend/ha_writer_frontend`）时必须额外包含：

```text
【写入包ID】...
【修改结果】success|failed
【失败原因】...（仅 failed 时）
【自检】回读关键片段/定位点（最小必要，要求给出 path:line 作为证据锚点）
```
## 5. 与 HelloAgents 阶段的对齐方式

- `evaluate`：常规需求评估在不扫描代码的前提下（只基于用户输入），默认并行 spawn `ha_product`/`ha_reviewer` 输出“评分建议 + 追问列表”；其中 `ha_reviewer` 只做风险报告，主代理汇总给出最终评分与下一步。
  - 当用户请求为“方案包评分评审/why-how-task 评审”时：优先使用 `spawn_agents_on_csv` 按 `#3.3` 的 slice 批量扇出做只读锚点核验（不可用则回退为普通并行；优先 `ha_explorer_fast` 口径），主代理汇总“已覆盖/缺失/未确认锚点清单”。
- `analyze`：优先使用 `spawn_agents_on_csv` 按 slice 批量扇出做“影响面定位/证据锚点补齐”（第 1 轮快扫；不可用则回退为普通并行），explorer 只负责范围收敛。
  - 第 2 轮：仅当主代理判定 scope 仍未收敛，才额外 spawn 1-2 个 `ha_explorer_deep` 对关键路径做深挖，输出仍以证据锚点为主。
- `design`：默认并行 spawn `ha_reviewer` 做风险报告；按需并行 spawn `ha_product`/`ha_ui_designer`/`ha_docs_writer`/`ha_test_engineer` 输出可直接粘贴段落，主代理统一定稿写入方案包（子代理不得写文件）。
- `design` / `develop` 的读证据审查：当改动面明确落在 Java/后端或 Vue/前端时，可额外并行 spawn `ha_reviewer_backend` / `ha_reviewer_frontend` 做栈专审，但不替代 `ha_reviewer` 的默认总审查。
- `develop`：默认串行写入；受控并行写入只允许 `ha_writer_*` 或已明确文件所有权的 `ha_lane_*` 按写入包落地，主代理统一验收与跑测试；长任务等待/轮询由 `monitor` 输出进度摘要。
