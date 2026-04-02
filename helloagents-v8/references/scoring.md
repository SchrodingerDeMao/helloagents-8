# 可复现评分机制（Scorecard v2）

> 目标：降低跨会话评分波动，让“评分=可复核的结论”，而不是主观印象。

本机制适用于任何项目/任何需求：既适用于“纯需求评估”，也适用于“方案包评分评审（v2 默认 `manifest + tracks + outputs`；v1 兼容 `why/how/task`）”。

## 内容一览

- 1) 核心概念（双分制）
- 2) 输入冻结（防止同名不同分）
- 3) 评分卡（总分10，机械化计算）
- 4) S_doc 与 S_ready 的计算规则
- 5) 输出格式（建议字段）

---

## 1) 核心概念（双分制 + 开工/交付分离）

为避免把“文档写得很好（高分）”误读为“已可交付”，并解决“可开工/可交付”被同一分数混用导致的口径漂移，评分输出分三层：

- **S_doc（方案表达分，0~10）**：只评“输入文本”是否写清楚（不做证据核验）。
- **S_ready（交付就绪分，0~10）**：在 S_doc 基础上，增加 **证据锚点核验 + 阻断项封顶**，用于回答“是否具备交付放行条件”。
- **开工/交付门禁（强约束，适用于 v2 方案包）**：当评分对象是 `plan_v2` 方案包且允许运行 `validate_package.py` 时，必须同时输出：
  - `start_gate`（是否可进入正式实现）与建议的 `start_score`（开工评分，推荐取 `min(stage_scores.design_freeze.doc_score, stage_scores.design_freeze.ready_score)`；若脚本提供顶层 `start_score` 字段，直接使用）。
  - `final_gate`（是否允许宣称“可提测/可交付/可上线”）。

**对外口径（强制）：**
- 若用户请求“评分/评审/打分”：**必须同时输出 S_doc 与 S_ready**；若评分对象是 v2 方案包且已运行 `validate_package.py`，还必须输出 `start_gate/start_score + stage_scores + final_gate`。
- 用户问“能不能开工”：只回答 `start_gate.passed + blocking_issues`（可附 `start_score`），不要用 `S_ready` 代替。
- 用户问“能不能宣称已完成交付”：只回答 `final_gate.passed + issues`。

---

## 2) 输入冻结（防止同名不同分）

评分前必须先冻结“本次评分输入清单”（文本或文件）：

- 方案包评审：v2 默认至少列出 `manifest.md + 关键 tracks/* + outputs/*`（若已生成），并附用户指定的真相源文档清单；`why/how/task` 仅 v1 兼容。
- 非方案包：列出用户本轮提供的需求文本/截图/日志范围。

**禁止规则（强制）：**
- **不得沿用输入里自带的分数**作为评分结果（可引用为“历史记录”，但必须重新按本评分卡计算）。

---

## 3) 评分卡（总分10，机械化计算）

评分维度沿用 HelloAgents 的 10 分模型（权重不变）：

1. 目标清晰度（0~2）
2. 问题现状（0~2）
3. 验收标准（0~3）
4. 范围边界（0~2）
5. 约束与风险（0~1）

### 3.1 目标清晰度（0~2）

每项 0.5 分（共 4 项）：

- **G1 一句话目标**：明确“要改变什么行为/结果”（不是泛泛描述）。
- **G2 关键定义/不变量**：至少 2 条（例如：闭环定义、禁止事项、语义冻结）。
- **G3 真相源/锚点清单**：至少 3 个锚点（文档/配置/代码路径均可）。
- **G4 非目标/假设**：明确 out-of-scope 或前置假设至少 2 条。

### 3.2 问题现状（0~2）

每项 0.5 分（共 4 项）：

- **C1 现状流程可描述**：现状怎么做/哪里痛（有场景）。
- **C2 可复现线索**：给出复现步骤/触发条件/样例数据（任一即可）。
- **C3 基线或采样方案**：有基线数据，或明确“如何采样统计”的方法（口径+窗口+样本）。
- **C4 约束前提**：环境差异/依赖系统/权限前置等至少 2 条。

### 3.3 验收标准（0~3）

每项 0.5 分（共 6 项）：

- **A1 用例矩阵**：存在用例级验收矩阵，且 **≥ 8 条**（不足 8 条该项记 0）。
- **A2 负向用例**：至少包含 2 类（如：无权限 403、输入非法 400、并发冲突、外部失败）。
- **A3 证据包**：定义“需要留存哪些证据”（接口请求/响应、SQL 对账、截图、日志等）。
- **A4 权限一致性**（条件项）：若需求涉及权限/鉴权/角色/审批等，必须包含“前端可见性 + 后端 200/403”对照验收；否则该项记 0。
- **A5 幂等/并发**（条件项）：若需求涉及并发/重复点击/重试/幂等等，必须包含“不重复副作用”的可证伪验收；否则该项记 0。
- **A6 性能/稳定性**（条件项）：若需求涉及批量/性能门禁/SLA 等，必须给出指标与统计口径（如 P90/P99、窗口）；否则该项记 0。

> 条件项判定（机械化）：只要需求文本或方案包出现关键词（权限/鉴权/角色/审批/幂等/并发/重试/批量/P90/P99/SLA/性能）即可判定“涉及”，触发对应条件项。

### 3.4 范围边界（0~2）

每项 0.5 分（共 4 项）：

- **S1 In/Out**：明确范围内/范围外至少各 2 条。
- **S2 影响面清单**：至少覆盖 2 类（接口/页面/DB/配置/任务/脚本/权限）。
- **S3 依赖与顺序**：有依赖关系或执行顺序（DAG/步骤均可）。
- **S4 回滚策略**：至少 2 级回滚策略或降级策略。

### 3.5 约束与风险（0~1）

每项 0.25 分（共 4 项）：

- **R1 风险与缓解**：至少 3 条风险，且每条有对应缓解措施。
- **R2 安全/EHRB**（条件项）：若涉及高风险行为（权限/认证/大规模数据写/生产操作等），必须有明确安全门禁或二次确认说明；否则记 0。
- **R3 未决项**：明确“待确认/未知点”至少 2 条，并给出谁来确认/何时确认（任一即可）。
- **R4 可观测性/审计**：说明日志/审计/监控/导出追溯至少 2 条。

---

## 4) S_doc 与 S_ready 的计算规则

### 4.1 S_doc（只看文本）

- 按上述条目逐项打分（0/满分；不做“感觉分”）。
- 条目满足即得分，不满足=0。

### 4.2 S_ready（证据锚点 + 封顶）

在 S_doc 的基础上增加两个规则：

**规则1：证据锚点核验**
- 对以下条目：G3、S2、A3、A4、A5、A6、R4，要求提供“证据锚点”，且在允许的情况下完成核验：
  - 证据锚点示例：文件路径、接口路径、配置 key、SQL 脚本路径、类/方法名等。
  - 核验方式建议：优先 `code-index`（find_files/search_code_advanced），兜底再读文件。
- 若条目触发“需锚点核验”但 **锚点缺失或无法核验**：该条在 **S_ready 记 0**（S_doc 不受影响）。

**规则2：阻断项封顶（用于稳定放行判断）**
- 若输入存在“阻断项/P0/门禁/Blocker”列表，且存在未完成项：**S_ready 最高封顶 8.5**（并在输出中列出未完成项）。
- 沿用原有硬门槛（与 evaluate 阶段保持一致）：
  - 验收标准 < 2 分，评分上限 7
  - 范围边界 < 1 分，评分上限 7
  - 出现 EHRB 且未说明关键安全条件，评分上限 6

> 说明：封顶是“就绪度”判定，不是否定方案价值；封顶原因必须可复述、可复核、可关闭。

---

## 5) 输出格式（建议字段）

当用户请求评分/评审时，输出中建议包含：

- `Scorecard=v2`（固定值）
- 输入冻结清单（文件/文本范围）
- `S_doc=` + 分项（5维度）
- `S_ready=` + 分项（5维度） + 封顶原因（如有）
- Top3 缺口（按“阻断项优先”）
- 证据锚点清单（已核验/缺失/无法核验）

若评分对象是 v2 方案包且已运行 `validate_package.py`，必须额外输出（用于避免“可开工”被误读为“可交付”）：

- `start_score=`（开工评分，推荐 `min(stage_scores.design_freeze.doc_score, stage_scores.design_freeze.ready_score)`；如脚本提供顶层 `start_score` 字段，优先读取）
- `start_gate=`（`passed + blocking_issues`）
- `stage_scores=`（至少列出 `design_freeze / implementation / acceptance` 的 `doc_score/ready_score/passed`）
- `final_gate=`（`passed + score + issues`）
- 若命中渐进式披露：额外输出 `progressive_contract` 的 4 个覆盖率指标（`interface_registry_coverage / field_registry_coverage / task_node_coverage / parallel_ready_coverage`）

---

## 6) `validate_package.py` 的阶段评分扩展（`score_contract_version=v4`）

为解决“方案包尚未到最终放行阶段时，`final_gate.score=0` 看起来像整包质量很差”的误解，脚本层新增**阶段评分**，但保持原有 `final_gate` 语义完全不变：

- `final_gate`：仍是**最终收口/最终放行门禁**，退出码与 `--require-finalized` 只看它。
- `stage_route`：当前方案包实际采用的阶段路线（无原型：`A→B→C`；有原型：`A→B→C→D`）。
- `stage_scores`：按阶段输出评分，字段固定为：
  - `doc_score`：该阶段文档/设计冻结度（0~10）
  - `ready_score`：该阶段推进就绪度/闭环度（0~10）
  - `score`：默认等于 `ready_score`
  - `passed`：该阶段是否已通过、可进入下一阶段
- `stage_gate`：阶段摘要，给出“当前所处阶段 / 上一已通过阶段 / 当前阻断项”。
- `start_gate`：开工门禁摘要，只回答“现在能不能进入正式实现阶段”；它会汇总 implementation 之前所有必过阶段的阻断项。
- `start_score`：开工评分（0~10），默认等价于 `min(stage_scores.design_freeze.doc_score, stage_scores.design_freeze.ready_score)`（仅为便捷读取的顶层冗余字段；不改变原有 `stage_scores/start_gate/final_gate` 语义）。

### 6.1 阶段定义（语义层）

- `design_freeze`：需求澄清、文档先行与方案冻结
- `prototype_review`：原型专项澄清/冻结/放行（仅 `prototype_intent=REQUIRED` 时适用）
- `implementation`：正式并行开发
- `acceptance`：跨角色 UAT、Release Gate 与主代理收口；若 `@acceptance_mode=CODE_QUALITY_ONLY`，标题切为“代码质量验收与主代理收口（线上联调后置）”

### 6.2 阶段评分标准（机械化）

#### A / `design_freeze`
- `doc_score` 主要看：`manifest + outputs + PRD + 流程图 + 前后端契约 + 测试/门禁文档` 是否齐全。
- `ready_score` 主要看：`why/how` 是否完成真相源回链、结构化契约是否齐全、五字段/追溯矩阵是否齐全、终端用户可见面门禁是否齐全、逐功能矩阵是否已经补到可执行粒度、是否仍残留占位符/未收口标记。
- `passed=true`：通常表示“方案已冻结，可以进入下一阶段”；对 HelloAgents_v8 来说，这一步现在还额外代表“已经具备正式开工所需的逐功能接口 / 字段 / 交互 / 测试矩阵”。

##### A-1. 逐功能矩阵的渐进式要求（HelloAgents_v8 强化口径）
- 需求确认后立即生成 4 类矩阵骨架：`frontend` 的“逐功能交互矩阵（开工必备）”、`backend` 的“逐功能接口/字段矩阵（开工必备）”、`integration` 的“逐功能接口/字段/交互/测试总矩阵（开工必备）”、`test-cases` 的“逐功能测试矩阵（开工必备）”。
- 若 `@progressive_disclosure=ENABLED`，还需同步生成接口级骨架：`backend` 的“接口级功能点任务矩阵（单接口单任务，强制）”、`frontend` 的“接口级前端联调任务矩阵（用于任务细分）”、`integration` 的“接口级四链路矩阵（traceId -> interfaceId -> caseId -> evidenceId）”。
- 阶段 A 中允许先写骨架，再渐进式补齐；但一旦要进入正式开发，这 4 类矩阵都必须补齐到逐功能可执行粒度。
- 当 `@task_api_granularity=INTERFACE` 时，`L1` 需要完成接口注册，`L2` 需要完成字段冻结，`L3` 需要完成证据与放行回链；`parallel_ready=true` 只能在 `L2` 及以上成立。
- “逐功能可执行粒度”的最低标准：每个 `traceId` 至少绑定 1 行完整矩阵，且该行的接口、字段、交互、测试列全部填满，不允许空单元格，也不允许 `[待补充]` / `[?]` / “草案”。
- 因此，`design_freeze.ready_score >= 8.5` 只表示“已经很接近开工”；只有 `design_freeze.passed=true` 且 `start_gate.passed=true`，才表示真正满足开工门禁。

#### B / `prototype_review`（按需）
- `doc_score` 主要看：原型交付轨道元信息、产出前置判定、原型工程环境、交付与验收说明是否齐全。
- `ready_score` 主要看：原型工程/交付物是否可用，`_validate_prototype_track` 是否通过。
- 若原型不需要：`applicable=false`，不参与当前包的阶段阻断。

#### `implementation`
- `doc_score` 主要看：`owner-matrix`、`write-packets`、`execution-packets/*`、`outputs/task.md` 是否完整。
- `ready_score` 主要看：任务 owner 对齐、执行包角色映射、任务回链索引、任务完成比例、失败/待确认任务数量。
- 这意味着：**开发尚未开始时，本阶段可以“文档分高、就绪分中等”，而不会被误判成 0 分。**

#### `acceptance`
- `doc_score` 主要看：测试用例数量是否达到最小覆盖、测试步骤/UAT/Postmortem 章节是否齐全、`release-gate` 固定分组是否齐全、接口与知识库门禁是否留痕、`@final_confirm` 声明是否存在。
- `ready_score` 主要看：`release-gate` 已闭环比例、`@final_confirm` 是否已切到 `YES`、`final_gate.score` 当前值。
- `passed=true`：等价于 `final_gate.passed=true`。

### 6.3 对外解释口径（强制）

- 当用户问“方案包开工评分/方案规划完整性”：优先输出 `start_score`（= `min(stage_scores.design_freeze.doc_score, stage_scores.design_freeze.ready_score)`）与 `start_gate.passed/blocking_issues`。
- 当用户问“这份方案包现在多少分”：优先解释 `stage_scores`，尤其是 `design_freeze / implementation / acceptance` 三段分布。
- 当用户问“现在能不能开工”：优先回答 `start_gate.passed` 与其 `blocking_issues`，不要只看 `design_freeze.ready_score`。
- 当用户问“能不能宣称已完成交付”：只回答 `final_gate.passed` 及其问题，不用 `stage_scores` 代替最终放行结论。
- 兼容原则：**新增字段不改旧字段**；`final_gate.score/passed/issues` 的含义、取值范围与退出码语义保持不变。

### 6.4 `progressive_contract` 指标（已落地）

当 `manifest.md` 启用接口模式（`@progressive_disclosure=ENABLED` 且 `@task_api_granularity=INTERFACE`）时，`validate_package.py` 会额外输出 `progressive_contract` 对象，用于解释“接口级冻结推进到了哪一步”。

- `enabled`：当前是否进入接口级渐进校验口径。
- `progressive_disclosure / granularity_level / task_api_granularity / parallel_ready`：manifest 当前生效的接口模式元信息。
- `interface_registry_coverage`：`backend / frontend / integration` 三份接口级矩阵是否都登记了同一批 `interface_id`。
- `field_registry_coverage`：每个接口是否都同时完成请求字段、响应字段、前端字段冻结。
- `task_node_coverage`：`outputs/task.md` 与接口级矩阵之间的任务主键是否已对齐到“单接口单任务”。
- `parallel_ready_coverage`：接口级并行开发就绪判定表是否已存在并满足要求。

解释建议：

- 当用户问“为什么这次评分还不能开工”，优先结合 `start_gate.blocking_issues` 与 `progressive_contract` 一起解释，而不是只报总分。
- 当 `granularity_level=L0` 时，`interface_registry_coverage=0/0`、`field_registry_coverage=0/0` 是允许的，表示“骨架已生成但尚未开始冻结接口/字段”。
- 当 `granularity_level>=L1` 时，`interface_registry_coverage` 应逐步拉满；当 `granularity_level>=L2` 时，`field_registry_coverage` 应逐步拉满；若 `parallel_ready=TRUE` 但这些指标未拉满，视为确定性阻断。
- 当 `@score_refine_mode=ENABLED` 时，应把 `progressive_contract` 中未覆盖的部分转译为“待补接口 / 待补字段 / 待补证据 / 待补门禁”清单，而不是只给抽象分数。
