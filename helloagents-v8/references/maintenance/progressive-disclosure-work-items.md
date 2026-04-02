# HelloAgents_v8 渐进式披露升级脚本改造拆单

## 使用说明
- 本文基于同目录文档 `progressive-disclosure-upgrade.md` 拆解脚本与模板改造任务。
- 本文现在同时承担“升级 backlog + 当前完成度台账”的作用；已落地项会在本页顶部先做状态汇总。
- 任务拆单遵循“先模板与规范、再生成、再 harden、再 validate、最后导出与迁移”的顺序。

## 当前完成度（2026-03）
- 已完成：`EPIC-00`、`EPIC-01`、`EPIC-02`、`EPIC-03`、`EPIC-04` 的核心脚本/模板能力已落地，包含 manifest 新元信息、接口级任务矩阵、`outputs/task.md` 接口模式展开、`progressive_contract` 覆盖率输出。
- 已完成：`EPIC-05` 中“按接口导出 issues CSV”与“保留旧标题级导出模式”已落地；`helloagents_plan_to_issues_csv.mjs` 会按 manifest 自动选择 `interface_matrix / task_headings`。
- 仍待完成：`EPIC-05 / TASK-05-03`（`migrate_package.py` 自动迁移旧包）；以及更细的评分缺口分桶、显式导出强制模式开关等增强项。
- 本页以下拆单继续保留，供后续主代理把剩余 backlog 再签发给实现代理。

## 范围边界
- In scope：模板目录、`../../scripts/create_package.py`、`../../scripts/harden_package.py`、`../../scripts/validate_package.py`、`../../scripts/helloagents_plan_to_issues_csv.mjs`、`../../scripts/migrate_package.py`、`../index.md`。
- Out of scope：立即重写所有历史方案包、立即改变现有多代理执行逻辑、立即移除旧标题级导出。

## 里程碑
- M1：冻结命名规则、manifest 元信息、模板骨架。
- M2：新建方案包可生成接口级与字段级骨架。
- M3：`outputs/task.md` 可按接口级粒度生成任务节点。
- M4：`validate_package.py` 能阻断未达 L2/L3 的接口。
- M5：CSV 与迁移链路兼容新旧两种模式。

## EPIC-00 规范冻结
### TASK-00-01 冻结主键命名规范
- 目标：冻结 `traceId`、`interface_id`、`field_id`、`evidence_id` 的命名与唯一性约束。
- 产物：升级设计文档定稿、命名规则附录。
- 影响文件：`progressive-disclosure-upgrade.md`
- 验收：主键生成规则与冲突策略明确，不再依赖口头约定。

### TASK-00-02 冻结阶段门禁与等级定义
- 目标：冻结 `L0`、`L1`、`L2`、`L3` 的进入条件、阻断条件与退出条件。
- 产物：阶段状态机说明、开工门禁与放行门禁定义。
- 影响文件：`progressive-disclosure-upgrade.md`
- 验收：实现代理可以据此写出校验脚本，而不需要额外猜规则。

### TASK-00-03 冻结 manifest 新元信息
- 目标：冻结 `@progressive_disclosure`、`@granularity_level` 等新字段。
- 产物：manifest 字段表、默认值与兼容说明。
- 影响文件：`progressive-disclosure-upgrade.md`
- 验收：模板与 `create_package.py` 的输入输出契约一致。

## EPIC-01 模板骨架升级
### TASK-01-01 升级 manifest 模板
- 目标：在 `../../helloagents-v8-templates/planv2-manifest-template.md` 中新增渐进式披露元信息。
- 影响文件：`../../helloagents-v8-templates/planv2-manifest-template.md`
- 验收：新模板包含新字段说明、默认值说明、旧字段兼容说明。

### TASK-01-02 升级后端接口模板
- 目标：在 `../../helloagents-v8-templates/planv2-track-backend-api-spec-template.md` 中新增接口注册表与字段冻结表。
- 影响文件：`../../helloagents-v8-templates/planv2-track-backend-api-spec-template.md`
- 验收：模板包含 `interface_id`、请求字段冻结表、响应字段冻结表、冻结状态字段。

### TASK-01-03 升级前后端对接模板
- 目标：把 `fe-be-contract` 提升为接口级并行开发 SSOT。
- 影响文件：`../../helloagents-v8-templates/planv2-track-integration-fe-be-contract-template.md`
- 验收：模板包含 `traceId -> interface_id -> field_id -> evidence_id` 回链矩阵。

### TASK-01-04 升级前端实现模板
- 目标：增加页面动作与接口映射，以及前端展示/提交/隐藏字段冻结表。
- 影响文件：`../../helloagents-v8-templates/planv2-track-frontend-implementation-and-interaction-template.md`
- 验收：模板能表达“一接口多页面消费”的从属关系。

### TASK-01-05 升级测试模板
- 目标：按接口粒度补齐测试矩阵、证据模板与冻结差异回填规范。
- 影响文件：`../../helloagents-v8-templates/planv2-track-test-test-cases-template.md`、`../../helloagents-v8-templates/planv2-track-test-test-procedure-template.md`
- 验收：每个变更接口都能在模板里找到对应测试与证据槽位。

### TASK-01-06 升级 release-gate 与执行包模板
- 目标：让 release-gate 与 execution-packets 支持接口级回链。
- 影响文件：`../../helloagents-v8-templates/planv2-track-acceptance-release-gate-template.md`、`../../helloagents-v8-templates/planv2-track-implementation-execution-packets-backend-template.md`、`../../helloagents-v8-templates/planv2-track-implementation-execution-packets-frontend-template.md`
- 验收：模板中出现稳定的 `interface_id` 维度，且与任务拆分保持一致。

## EPIC-02 方案包生成升级
### TASK-02-01 扩展 `create_package.py` 参数与默认值
- 目标：支持新的 manifest 元信息与默认骨架模式。
- 影响文件：`../../scripts/create_package.py`
- 验收：新建方案包默认写入 `@progressive_disclosure=ENABLED` 等字段。

### TASK-02-02 生成接口级与字段级空骨架
- 目标：创建方案包时自动生成接口注册表、字段冻结表、证据模板标题。
- 影响文件：`../../scripts/create_package.py`
- 验收：即使需求未完全澄清，也能生成最细结构而不伪造业务字段。

### TASK-02-03 保持旧行为兼容
- 目标：让不启用新开关的方案包仍保持旧模板与旧流程。
- 影响文件：`../../scripts/create_package.py`
- 验收：旧参数调用结果与当前版本兼容，无破坏性变化。

## EPIC-03 输出视图与任务裂变升级
### TASK-03-01 新增接口级解析器
- 目标：从接口注册表与字段冻结表中解析稳定的接口级任务输入。
- 影响文件：`../../scripts/harden_package.py`
- 验收：解析结果包含 `traceId`、`interface_id`、owner、冻结等级、阻断状态。

### TASK-03-02 按接口生成 `outputs/task.md`
- 目标：让正式研发阶段按 `interface_id` 裂变任务，而不是仅按 execution packet 聚合。
- 影响文件：`../../scripts/harden_package.py`
- 验收：每个变更接口在 `outputs/task.md` 中都有唯一任务节点。

### TASK-03-03 未冻结接口自动生成待补任务
- 目标：当接口未达 L2 时，生成“待补字段冻结”任务而不是“正式实现任务”。
- 影响文件：`../../scripts/harden_package.py`
- 验收：用户能从输出视图直接看到当前缺口，而不是误以为可以开工。

### TASK-03-04 保持 execution-packets 说明价值
- 目标：保留 execution-packets 作为实施说明与 owner 边界，但不再作为唯一任务主键来源。
- 影响文件：`../../scripts/harden_package.py`
- 验收：生成结果同时保有接口级任务与实施说明链接。

## EPIC-04 校验与评分升级
### TASK-04-01 增加接口覆盖率校验
- 目标：新增 `interface_registry_coverage`，要求每个变更接口都登记唯一 `interface_id`。
- 影响文件：`../../scripts/validate_package.py`
- 验收：缺失接口注册时能给出确定性阻断错误。

### TASK-04-02 增加字段冻结覆盖率校验
- 目标：新增 `field_registry_coverage`，要求请求/响应字段达到冻结标准。
- 影响文件：`../../scripts/validate_package.py`
- 验收：字段表缺行、空单元格、占位符都能被机械化识别。

### TASK-04-03 增加任务映射与并行就绪校验
- 目标：新增 `task_node_coverage` 与 `parallel_ready_coverage`。
- 影响文件：`../../scripts/validate_package.py`
- 验收：只有所有变更接口达 L2 才允许 `parallel_ready=true`。

### TASK-04-04 评分输出缺口任务化
- 目标：在评分结果中输出待补接口、待补字段、待补证据清单。
- 影响文件：`../../scripts/validate_package.py`、`../scoring.md`
- 验收：评分结果可以直接转译成补齐任务，而不是只给分数。

## EPIC-05 CSV 导出与迁移升级
### TASK-05-01 按接口导出 issues CSV
- 目标：把 `helloagents_plan_to_issues_csv.mjs` 的主展开粒度升级为接口级。
- 影响文件：`../../scripts/helloagents_plan_to_issues_csv.mjs`
- 验收：导出结果每行至少包含 `traceId`、`interface_id`、owner、refs。

### TASK-05-02 保留旧标题级导出模式
- 目标：通过 manifest 开关兼容旧标题级导出。
- 影响文件：`../../scripts/helloagents_plan_to_issues_csv.mjs`
- 验收：旧包导出结果不被破坏，新旧模式可共存。

### TASK-05-03 扩展迁移脚本
- 目标：让 `migrate_package.py` 自动补齐 manifest 新字段与接口级骨架。
- 影响文件：`../../scripts/migrate_package.py`
- 验收：迁移后的旧包可以逐步进入新校验体系，但不会伪造字段细节。

## EPIC-06 文档、导航与示例升级
### TASK-06-01 增补 references 导航
- 目标：把升级设计与拆单文档加入 `../index.md`。
- 影响文件：`../index.md`
- 验收：维护者能从导航快速找到升级设计与任务拆单文档。

### TASK-06-02 补充使用示例
- 目标：为新开关与新粒度准备示例调用方式。
- 影响文件：`SKILL.md`、`../package.md`、`../scoring.md`
- 验收：维护者能看懂如何创建新包、如何评分、如何切到接口级任务模式。

### TASK-06-03 准备最小演示包
- 目标：准备一个最小样例，覆盖 `L0 -> L3` 的补细过程。
- 影响文件：建议新增到 `examples/` 或测试用 fixtures 目录。
- 验收：能用样例回归 `create -> harden -> validate -> export` 的完整链路。

## EPIC-07 验证与发布
### TASK-07-01 验证新包流程
- 目标：验证新创建方案包的生成、hardening、校验、导出闭环。
- 影响文件：`../../scripts/create_package.py`、`../../scripts/harden_package.py`、`../../scripts/validate_package.py`、`../../scripts/helloagents_plan_to_issues_csv.mjs`
- 验收：新包在不同冻结等级下能得到正确的阻断与任务展开结果。

### TASK-07-02 验证旧包兼容
- 目标：验证旧包在未迁移前仍能按旧逻辑工作。
- 影响文件：同上。
- 验收：旧包不因新逻辑默认启用而中断现有流程。

### TASK-07-03 验证迁移链路
- 目标：验证旧包迁移到新元信息与新模板后的表现。
- 影响文件：`../../scripts/migrate_package.py`、`../../scripts/validate_package.py`
- 验收：迁移后的旧包能逐步满足接口级校验，不产生伪造字段。

## 推荐签发顺序
1. `EPIC-00` 与 `EPIC-01` 由主代理或文档代理先完成。
2. `EPIC-02` 与 `EPIC-03` 可以分配给不同实现代理并行推进，但都依赖模板先冻结。
3. `EPIC-04` 在 `EPIC-02/03` 基础上推进，避免校验规则先于数据结构落地。
4. `EPIC-05` 在接口级任务模型稳定后推进，减少重复改造 CSV 映射逻辑。
5. `EPIC-06` 与 `EPIC-07` 作为收口阶段执行。

## 放行条件
- 升级设计文档已冻结，命名规则与阶段门禁无未决项阻断。
- 新模板可稳定生成接口级与字段级空骨架。
- `harden_package.py` 能为每个变更接口生成唯一任务节点。
- `validate_package.py` 能对未达 L2/L3 的接口给出机械化阻断。
- CSV 导出与迁移链路对新旧包都可用。
