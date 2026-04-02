# HelloAgents_v8 渐进式披露与接口级冻结升级设计

## 文档定位
- 本文是 `HelloAgents_v8` 的升级蓝图与落地对照文档：既记录设计目标，也同步当前脚本已实现的行为。
- 当前已落地范围：`create_package.py` 默认写入渐进式披露元信息；`harden_package.py` 支持接口级任务展开；`validate_package.py` 输出 `progressive_contract` 覆盖率指标；`helloagents_plan_to_issues_csv.mjs` / `export_plan_to_issues_csv.py` 支持 manifest-aware 双模式导出。
- 当前仍保留 backlog 的范围：`migrate_package.py` 的自动迁移增强、更细粒度的缺口分类与更多显式导出开关。
- 本文面向模板目录、脚本目录与 references 文档的维护者，以及后续负责编写升级脚本任务的主代理。

## 当前实现状态（2026-03）
- 已完成：manifest 新元信息默认值、接口级矩阵骨架、接口模式下 `outputs/task.md` 任务裂变、`progressive_contract` 覆盖率输出、issues CSV 的 `task_headings / interface_matrix` 双模式导出。
- 已兼容：未声明新元信息的历史方案包继续走旧逻辑，不强制切到接口级模式。
- 未完成：`migrate_package.py` 自动补齐旧包 manifest 新字段与接口级骨架；更细的 `progressive_contract` 缺口分桶；更显式的 CSV 强制模式开关。

## 背景与升级前问题
- 当前 `HelloAgents_v8` 已具备阶段化执行、逐功能矩阵、release-gate 门禁与多代理协作能力。
- 以下问题描述用于说明本轮升级前的历史痛点，不代表当前脚本仍保持旧行为。
- 升级前，主键主要以 `traceId` 为主，适合功能点级追溯，但不足以支持“每个接口一任务节点”。
- 升级前，`harden_package.py` 主要从 `execution-packets/*.md` 组装任务，不能天然从接口矩阵自动裂变任务。
- 升级前，`validate_package.py` 更偏矩阵完整性校验；当前已补齐 `progressive_contract` 覆盖率输出，但更细的“字段冻结状态机”仍在 backlog。
- 升级前，`helloagents_plan_to_issues_csv.mjs` 以标题/checkbox 为主要展开粒度，不利于把接口作为稳定执行主键。

## 升级目标
- 支持按需求澄清阶段渐进补细，而不是一次性伪造完整接口字段定义。
- 支持把每个变更接口收敛为唯一 `interface_id`，并作为实现、测试、证据、台账的共同主键。
- 支持冻结请求/响应字段到可直接执行的程度，最终能收敛到“每个接口的入参和返回字段都冻结”。
- 支持 `outputs/task.md`、`execution-packets/*.md`、`issues.csv` 统一按接口级粒度展开。
- 支持 `ha_lane_backend`、`ha_lane_frontend` 以 `fe-be-contract` 为 SSOT 并行实现，减少跨代理冲突。

## 非目标
- 本提案不要求在需求早期就补齐所有真实字段值。
- 本提案不改变 `HelloAgents_v8` 现有阶段 A/B/C/D 的主流程，只增强每个阶段的冻结深度。
- 本提案不要求一次性迁移所有历史方案包，必须保留对旧包的兼容通道。

## 设计原则
- 真相源优先：用户指令、现有文档、代码实现优先于通用经验。
- 渐进冻结：先冻结骨架，再冻结接口，再冻结字段，最后冻结证据。
- 一等主键：`traceId`、`interface_id`、`field_id`、`evidence_id` 都必须是显式字段，而不是从自然语言里推断。
- 评分驱动补细：评分不仅输出分数，还输出缺口与待补任务。
- 双轨兼容：新包启用新模型，旧包可增量迁移，不强制一次性切换。
- 并行受控：并行实现只能消费冻结后的接口卡，不允许子代理自行猜接口字段。

## 核心模型
### 1. 三层业务主键
- `traceId`：功能点级主键，用于产品、交互、测试、放行的大闭环追溯。
- `interface_id`：接口级主键，用于研发执行、并行开发、CSV 台账、执行任务拆分。
- `field_id`：字段级主键，用于请求/响应字段冻结、差异比对、回归阻断。
- `evidence_id`：证据级主键，用于测试执行、release-gate 回填、最终放行审计。
- 可选 `view_id`：页面视图级从属主键；当一个接口被多个页面消费时使用，但不替代 `interface_id`。

### 2. 主键生成建议
- `traceId`：沿用现有方案包约定。
- `interface_id`：建议使用 `METHOD + PATH` 规范化生成，例如 `POST__api_course_create`。
- `field_id`：建议使用 `interface_id + direction(request|response) + json_path` 生成，例如 `POST__api_course_create__request__payload.name`。
- `evidence_id`：建议使用 `interface_id + case_id + sequence` 生成，例如 `POST__api_course_create__CASE-01__01`。
- 若存在冲突，追加稳定后缀；命名规则必须先在文档冻结，再落脚本。

## 渐进式披露状态机
### L0：功能骨架冻结
- 目标：冻结功能点、页面入口、角色、动作、是否涉及接口。
- 必要字段：`traceId`、功能点标题、入口、角色、是否涉及接口、owner。
- 允许状态：接口路径与字段仍可为“待澄清”，但必须显式标记未冻结。
- 开工限制：未达到 L1 的功能点不得生成接口级执行任务。

### L1：接口注册冻结
- 目标：冻结接口存在性与消费关系，但不要求字段全量冻结。
- 必要字段：`interface_id`、`path`、`method`、`owner`、`consumer`、`permission`、`idempotency`。
- 最低要求：每个变更接口都必须登记为唯一 `interface_id`，并至少映射 1 个 `traceId`。
- 开工限制：未达到 L1 的接口不得进入 `outputs/task.md` 的正式实现清单。

### L2：字段契约冻结
- 目标：冻结请求/响应字段、错误码、鉴权与兼容口径。
- 必要字段：`field_id`、方向、JSON 路径、类型、必填、枚举、空值策略、展示映射、提交映射。
- 最低要求：所有变更接口都必须补齐请求/响应字段表，且不存在 `[待补充]`、`[?]`、空单元格。
- 开工限制：未达到 L2 的接口不得进入正式前后端并行开发。

### L3：证据与放行冻结
- 目标：冻结测试用例、证据模板、回滚方案、release-gate 回填口径。
- 必要字段：`case_id`、`evidence_id`、回滚策略、发布窗口、证据回链位置。
- 最低要求：接口的测试步骤、证据模板与 release-gate 条目能互相回链。
- 放行限制：未达到 L3 的接口不得宣称“已完成交付”或“已具备发布条件”。

## Manifest 元信息扩展建议
- `@progressive_disclosure: ENABLED|DISABLED`
- `@granularity_level: L0|L1|L2|L3`
- `@task_api_granularity: FEATURE|INTERFACE`
- `@field_freeze_mode: NONE|REQUEST_RESPONSE`
- `@score_refine_mode: ENABLED|DISABLED`
- `@parallel_unit: FEATURE|INTERFACE`
- `@interface_id_strategy: METHOD_PATH|MANUAL`
- `@field_id_strategy: INTERFACE_DIRECTION_PATH|MANUAL`
- `@parallel_ready: true|false`
- 这些字段建议先在 `planv2-manifest-template.md` 增补，并由 `create_package.py` 写入默认值。

## Tracks 与模板升级方案
### 1. `../../helloagents-v8-templates/planv2-manifest-template.md`
- 新增渐进式披露元信息区块。
- 明确 `@task_release_gate_granularity` 与 `@task_api_granularity` 的区别。
- 明确 `@granularity_level=L2` 是进入正式并行开发的最低门槛。

### 2. `../../helloagents-v8-templates/planv2-track-backend-api-spec-template.md`
- 新增“接口注册表”章节，至少包含 `traceId`、`interface_id`、`path`、`method`、`owner`、`consumer`。
- 新增“请求字段冻结表”和“响应字段冻结表”。
- 新增 `freeze_state`、`freeze_version`、`compatibility_strategy` 列。
- 新增“接口级放行约束”，明确未达 L2/L3 的行为限制。

### 3. `../../helloagents-v8-templates/planv2-track-integration-fe-be-contract-template.md`
- 把 `fe-be-contract` 升级为接口级并行开发的唯一 SSOT。
- 新增 `traceId -> interface_id -> field_id -> evidence_id` 回链矩阵。
- 新增“字段冻结差异表”和“阶段迁移说明”。
- 新增 `parallel_ready` 判定区块，用于说明当前包是否具备并行实现条件。

### 4. `../../helloagents-v8-templates/planv2-track-frontend-implementation-and-interaction-template.md`
- 新增“页面动作与接口映射表”。
- 当一个接口被多个视图消费时，允许登记 `view_id`，但任务主键仍以 `interface_id` 为准。
- 新增“前端展示/提交/隐藏字段冻结表”。

### 5. `../../helloagents-v8-templates/planv2-track-test-test-cases-template.md`
- 新增“接口级测试矩阵”，每行至少绑定 1 个 `interface_id`。
- 新增“字段冻结回归矩阵”，用于验证字段改名、改类型、改可见性的阻断规则。
- 新增“阶段差异回归矩阵”，用于验证 L1/L2/L3 不同阶段的可执行范围。

### 6. `../../helloagents-v8-templates/planv2-track-test-test-procedure-template.md`
- 新增按 `interface_id` 与 `evidence_id` 命名的证据模板。
- 新增“冻结差异回填规范”，要求留痕字段变更证据。
- 新增“多代理执行回链要求”，确保每个证据模板能回链到同一接口卡。

### 7. `../../helloagents-v8-templates/planv2-track-acceptance-release-gate-template.md`
- 新增接口级放行门禁：当前脚本实际输出名为 `interface_registry_coverage`、`field_registry_coverage`、`task_node_coverage`、`parallel_ready_coverage`；若文档沿用旧名，应同时标注旧名→新名映射，避免和脚本结果脱节。
- 新增“解冻审批 -> 再冻结”门禁，防止字段冻结后被静默修改。
- 保持现有固定顺序不变，但允许 release-gate 按接口逐条回填。

### 8. `../../helloagents-v8-templates/planv2-track-implementation-execution-packets-*.md`
- 把当前“按 owner 聚合”的执行包升级为“按 owner 聚合 + 按接口拆行”。
- 每个执行包条目至少包含：`traceId`、`interface_id`、目标文件、预期变更、验收口径。
- `backend.md` 与 `frontend.md` 的任务展开应与 `outputs/task.md` 一致。

## 脚本升级方案
### 1. `../../scripts/create_package.py`
- 识别新的 manifest 元信息开关，并写入默认值。
- 在创建方案包时默认生成接口注册表、字段冻结表、证据模板骨架。
- 当用户未澄清字段时，仅生成最细骨架，不伪造请求/响应字段。
- 为后续 `harden_package.py` 预留固定标题与表头，减少解析分支。

### 2. `../../scripts/harden_package.py`
- 新增接口级任务生成器，优先从接口注册表而不是 execution-packets 抽主任务。
- 保留 execution-packets 作为实施说明来源，但不再作为唯一任务主键来源。
- `outputs/task.md` 的正式开发章节改为按 `interface_id` 裂变。
- 当接口未达 L2 时，自动生成“待补字段冻结”而不是“正式实现任务”。

### 3. `../../scripts/validate_package.py`
- 当前已落地的真实指标名为：`interface_registry_coverage`（接口注册覆盖率）。
- 当前已落地的真实指标名为：`field_registry_coverage`（字段冻结覆盖率）。
- 当前已落地的真实指标名为：`task_node_coverage`（接口任务节点映射覆盖率）。
- 当前已落地的真实指标名为：`parallel_ready_coverage`（并行就绪覆盖率）；只有所有变更接口达到至少 L2，才允许 `parallel_ready=true`。
- 保留现有 `stage_scores`、`stage_gate.start_gate`（兼容别名：顶层 `start_gate`）、`final_gate` 结构，只增强评分维度与阻断规则。

### 4. `../../scripts/helloagents_plan_to_issues_csv.mjs`
- 导出粒度从“标题/checkbox”为主升级为“接口行为行”为主。
- 每一行 issues 至少包含 `traceId`、`interface_id`、owner、refs、acceptance_criteria。
- 对旧包保留原有标题级导出逻辑，通过 manifest 开关决定使用哪种模式。

### 5. `../../scripts/migrate_package.py`
- 新增从旧包迁移到新元信息与新模板标题的能力。
- 自动补齐 manifest 新字段与接口注册表空骨架。
- 对不能自动迁移的旧内容明确标记“待人工冻结”，避免伪造精细结构。

## 评分与补细机制
- 评分继续保留 `S_doc` 与 `S_ready` 双分制，但对 v2 方案包对外必须做“开工/交付分离”：
  - 开工口径：`start_gate.passed + blocking_issues`，并以 `start_score`（= `min(stage_scores.design_freeze.doc_score, stage_scores.design_freeze.ready_score)`）作为“方案包开工评分”。
  - 交付口径：只看 `final_gate.passed`（Release Gate 与真实执行证据闭环），不得用 `start_score/S_ready` 替代。
- 在 `S_ready` 基础上增加 4 个机械化覆盖率指标：
- `interface_registry_coverage`
- `field_registry_coverage`
- `task_node_coverage`
- `parallel_ready_coverage`
- 每次评分除给出分数外，还必须产出“待补接口、待补字段、待补证据、待补门禁”的清单。
- 当 `@score_refine_mode=ENABLED` 时，评分结果应可直接转译为补齐任务，而不是仅给出文字建议。

## 多代理并行实现协议
- `tracks/integration/fe-be-contract.md` 是接口级并行开发的唯一契约入口。
- `ha_lane_backend` 只消费被签发的 `interface_id` 子集，不得自行发明字段或扩展路径。
- `ha_lane_frontend` 只消费已达 L2 的接口卡；若接口未达 L2，则只能回填“待冻结项”。
- 主代理独占：任务签发、补丁合入、测试执行、release-gate 裁决。
- 若多个接口映射到同一文件，必须通过 owner matrix 或 write packet 显式划分责任，避免子代理写同一文件。

## 兼容与迁移策略
- 新建方案包默认启用：`@progressive_disclosure=ENABLED`。
- 存量方案包默认保持兼容，不强制切换到接口级粒度。
- 旧包可通过 `migrate_package.py` 渐进补齐新字段，再逐步切到接口级任务生成模式。
- `helloagents_plan_to_issues_csv.mjs` 必须同时支持旧标题级与新接口级导出，避免历史执行台账断裂。
- `validate_package.py` 的新阻断项默认只对新包生效；旧包需要显式开启后才执行严格模式。

## 建议实施顺序
1. 先冻结本设计文档中的命名规范与阶段门禁。
2. 再升级模板，使新方案包从一开始就拥有最细骨架。
3. 然后升级 `create_package.py` 与 `migrate_package.py`。
4. 再升级 `harden_package.py`，切换到接口级任务生成。
5. 最后升级 `validate_package.py` 与 CSV 导出链路。

## 验收标准
- 新方案包创建后，默认包含 `interface_id` 与 `field_id` 骨架，而不伪造真实字段内容。
- 方案包达到 L2 时，所有变更接口都能在 `outputs/task.md` 中映射为唯一任务节点。
- 方案包达到 L3 时，所有变更接口都能回链到测试模板、证据模板、release-gate 台账。
- `validate_package.py` 能对“未达 L2 禁止开工、未达 L3 禁止放行”给出机械化阻断。
- 旧包在未迁移前仍能通过原有流程创建、hardening、validate 与 CSV 导出。

## 未决问题
- `interface_id` 与 `field_id` 的最终命名规范是否允许人工覆写。
- 大型方案包（例如 100+ 接口）下的 CSV 导出体量与分页策略。
- 历史 `issues.csv` 的状态迁移策略是否采用“映射继承”或“重新建账”。
- `parallel_ready` 是推导值还是 manifest 显式字段，仍需在脚本实现前冻结。
