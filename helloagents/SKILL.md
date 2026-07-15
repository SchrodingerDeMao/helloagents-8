---
name: helloagents
description: HelloAgents v9（SSOT + 可选模块 + 方案包台账 `ledgers/**/ledger.csv` + `write_scope`）文档先行工作流。Use when 需要创建/校验/推进方案包（`manifest.md`、`tracks/**`、`outputs/task.md`、`tracks/acceptance/release-gate.md`），并希望用“多会话单台账认领”并行推进；包含反西瓜六步（Pre-mortem/DoD/追溯矩阵/UAT/Release Gate/Postmortem）软门禁与可选硬门禁校验（`validate_package.py --require-quality-gates`）。
compatibility: Python 3.11+
metadata:
  skill-version: "9.3.0"
  change_type: breaking-change
  multi_agent: "false"
---

# HelloAgents（v9）- SSOT 最少上下文 + 可选模块 + 多会话台账执行

## 0. 你要达成的目标（一句话）
把任何需求收敛为“4 层最少真相源（SSOT）”，然后由这些 SSOT 驱动生成可选的前端/后端/原型/对接/测试模块文档；执行层用方案包台账 `ledgers/**/ledger.csv` 拆分任务并绑定 `write_scope`，让多个会话并行但不互相撞文件。

### 0.1 何时使用

- 你要启动/升级一个中等以上复杂度需求：需要先冻结口径，再推进实现与验收。
- 你希望把协作方式从“多代理并行写代码”改成“多会话并行认领台账”（避免写入打架）。
- 你需要可追溯与可验收：SSOT、ledger、Release Gate 与证据回链必须能串起来。

### 0.2 何时不使用

- 只是小修小补、且不涉及契约/流程/验收口径：更适合直接走轻量修复流程（不需要 SSOT/ledger），例如直接改代码并运行项目测试。
- 你明确要 spawn 子代理并行写正式代码：本技能默认不走“多代理并行写入”，更适合使用你环境中的多代理编排流程（避免与 ledger 并行的写入边界冲突）。
- 你只想生成 PRD/做 UI 设计参考：优先直接使用对应 vendored 技能（如 `helloagents-v9-prd-generator`、`helloagents-v9-ui-ux-pro-max`）。

### 0.3 Inputs（输入）

- `<project-root>`：目标项目根目录（方案包会写到 `<project-root>/helloagents/plan/...`）。
- `<feature>`：方案包 feature 名（用于目录名）。
- `manifest.md` 元信息（核心必填）：`@delivery_intent/@prototype_mode/@phase/@requirement_score/@enabled_task_modules/@execution_master`；（推荐可选）：`@frontend_stack/@backend_stack/@integration_profile/@plan_topology/@package_size_mode`（完整清单见 `references/state.md`）。

### 0.4 Outputs（输出）

- 方案包目录：`helloagents/plan/YYYYMMDDHHMM_<feature>/`
- SSOT：`tracks/product/*`、`tracks/data/*`
- 执行载体：方案包台账 `ledgers/**/ledger.csv` + `outputs/tasks/**`
- 汇总裁决：`tracks/acceptance/release-gate.md`

### 0.5 Workflow（工作流概览）

> 建议先跑脚本 `--help` 再执行；不要为了“节省时间”去读脚本源码（脚本作为黑盒更稳定）。

1) 建包：`create_package.py`（Phase A：生成 SSOT 基础文件 + data 两本台账（含 product/ux 流程图骨架；不生成实现/对接/测试模块）；默认文件清单见 `references/package.md` 2.1 节）  
2) 冻结 SSOT（4 份）→ 校验：`validate_package.py`  
3) 评分达标进入 Phase E：`advance_phase.py` / `continue_package.py` 生成可选模块  
4) 多会话并行按台账执行 → 汇总证据到 Release Gate → 交付前强门禁（可选质量门禁）

## 1. 核心原则（v9 强制）

### 1.1 最少真相源链路（SSOT，硬门禁）
下游任何模块（frontend/backend/ui/integration/test）都必须是**消费者**，不得反向创造字段/状态/流程。

SSOT 固定顺序：

1. `tracks/product/requirement-source.md`（需求真相源落盘载体）
2. `tracks/product/prd.md`（产品 PRD）
3. `tracks/data/schema-baseline.md`（需求范围数据模型与 Schema 基线）
4. `tracks/data/interaction-model.md`（数据交互业务模型：伪代码/流转/事务/幂等/补偿/状态迁移）

### 1.2 可选模块（按意图生成）
通过 `manifest.md` 元信息决定是否生成模块与台账：

- `@delivery_intent = FULLSTACK | FRONTEND_ONLY | BACKEND_ONLY`
- `@prototype_mode = SEPARATE | FRONTEND_AS_PROTOTYPE | SKIP`
- `@phase = A | B | C | D | E | F | G | H`
- `@requirement_score = 0-10`（进入阶段 E+ 的硬门禁：必须 >=9；A-D 可先填 0）
- `@enabled_task_modules = auto | <comma-separated>`
- `@execution_master = LEDGER_MASTER`（当前唯一支持；其他值会被脚本阻断）

### 1.3 多会话并行的唯一方式：台账（ledger）+ 写入边界（write_scope）
- 一个会话一次只认领一本方案包台账 `ledgers/**/ledger.csv`（或其中一个任务片段），且只能在该台账的 `write_scope` 内写入。
- 共享文件（如 `manifest.md`、`outputs/task.md`、`tracks/acceptance/release-gate.md`）只允许主控会话串行回写。
- 任何“为了跑通而静默降级/吞错/假成功”的行为禁止引入（No Silent Fallbacks）。

`write_scope` 的 v1 语法规范见：`references/write-scope.md`。

### 1.4 反西瓜六步门禁（质量门禁，兼容 v9 模块独立）

v9 不把六步做成“集中式大流程”，而是按“SSOT 冻结 → 模块独立执行与验收 → Release Gate 汇总裁决 → Postmortem（按需）”分层落地。

- 口径与落点说明：`references/anti-watermelon-6steps.md`
- 模板软门禁（新建方案包自动带出）：
  - `tracks/acceptance/release-gate.md`（六步标题结构 + 汇总说明）
  - `tracks/test/test-procedure.md`（验收执行顺序 + 证据要求）
  - `ledgers/test/*-acceptance/ledger.csv`（最后一行 `notes` 提供“回写片段”规范）
- 可选硬门禁（默认关闭，按需启用）：`validate_package.py --require-quality-gates`

## 2. 快速开始（推荐顺序）

> 命令写法约定：
> - 示例统一写成 `python "<path-to-skill>/scripts/..." ... --path "<project-root>"`，以兼容空格/中文路径。
> - Windows 推荐使用 `python -X utf8`（其余平台也可用）。
> - 如果你已 `cd <path-to-skill>`，可把 `<path-to-skill>/` 省略；但仍建议给 `--path "<project-root>"` 加引号。

1. 创建方案包骨架（默认 Phase A：生成 SSOT 基础文件 + data 两本台账（不生成实现/对接/测试模块）；默认文件清单以 `references/package.md` 2.1 节为准）：
   - `python "<path-to-skill>/scripts/create_package.py" <feature> --path "<project-root>" --delivery-intent FULLSTACK --prototype-mode FRONTEND_AS_PROTOTYPE`
   - `--schema-truth-source` 默认 `AUTO`（自动发现项目 Schema 真相源）；可显式传 `<relative-path>` 覆盖，或设 `NONE/SKIP` 关闭。
   - `--kb-sync-mode` 默认 `AUTO`（按已完成模块自动发现知识库文件并在验收强门禁校验）；可设 `NONE/SKIP` 关闭。
   - 如需固定某个模块域的知识库文件，可用：`--kb-sync-backend-paths/--kb-sync-frontend-paths/--kb-sync-integration-paths/--kb-sync-test-paths/--kb-sync-data-paths`（`|` 分隔相对路径）。
2. 先完成 SSOT 4 份文档（只写事实与冻结口径，不写实现）：
   - `tracks/product/requirement-source.md`
   - `tracks/product/prd.md`
   - `tracks/data/schema-baseline.md`
   - `tracks/data/interaction-model.md`
3. 校验门禁（缺任何 SSOT、Schema 增量脚本缺失或依赖链不完整都应 hard fail）：
   - 若 `tracks/data/schema-baseline.md` 在“增量设计”声明了字段/表变更，必须同步维护 `tracks/data/schema-migration.sql`（DDL 至少覆盖所有声明字段）。
   - 若本需求无库结构变更，`tracks/data/schema-migration.sql` 需显式标记 `NO_SCHEMA_CHANGE=YES`。
   - 验收（`--require-finalized`）时，默认会自动发现项目 Schema 真相源并校验增量字段/表同步；若 `manifest.md` 配置 `@schema_truth_source=<相对项目根路径>` 则按该路径校验，设为 `NONE/SKIP` 则跳过。
   - 验收（`--require-finalized`）时，还会按“已完成模块台账”触发知识库同步门禁：
     - 后端模块完成 → 校验后端知识库回链
     - 前端/UI 模块完成 → 校验前端知识库回链
     - 对接模块完成 → 校验对接知识库回链
     - 测试模块完成 → 校验测试知识库回链
     - 数据模块完成 → 校验数据知识库回链
   - 默认自动发现（`@kb_sync_mode=AUTO`）；可在 `manifest.md` 用 `@kb_sync_*_paths` 显式指定文件，或设 `NONE/SKIP` 跳过对应域。
   - `python "<path-to-skill>/scripts/validate_package.py" <package> --path "<project-root>"`
   - 开工前建议：`python "<path-to-skill>/scripts/validate_package.py" <package> --path "<project-root>" --require-executable`
   - 交付前建议：`python "<path-to-skill>/scripts/validate_package.py" <package> --path "<project-root>" --require-finalized`
4. 需求评分（>=9）后，进入阶段 E，选择并生成“可选实现模块”（推荐第二会话执行）：
   - 推荐（自动识别阶段 + 给选项）：`python "<path-to-skill>/scripts/continue_package.py" <package> --path "<project-root>"`
   - 选择并执行（多选）：`python "<path-to-skill>/scripts/continue_package.py" <package> --path "<project-root>" --select ui,frontend,backend --apply`
   - 或手工推进：`python "<path-to-skill>/scripts/advance_phase.py" <package> --path "<project-root>" --to E --score 9 --enable frontend/static,backend/implementation`
   - UI 原型模块会按 `@prototype_mode` 自动映射为 `ui/prototype` 或 `ui/frontend-prototype`（二选一）
5. 生成/更新执行视图与台账（保持 task/ledger 的主键一致）：
   - `python "<path-to-skill>/scripts/harden_package.py" <package> --path "<project-root>"`
   - 会刷新：`outputs/task.md`、`ledgers/index.md`、以及每个模块分片 `outputs/tasks/**` 内的 `task-slice-ledger` 自动区块（稳定主键 + write_scope）
6. 并行执行（多会话）：
   - 每个会话只打开并执行自己台账对应的 `outputs/tasks/**` 分片与方案包台账 `ledgers/**/ledger.csv`
   - 不允许跨台账写共享文件；如需改 SSOT，必须由主控会话发起“契约变更”并触发下游失效重生成
   - 每次提交前建议：`python "<path-to-skill>/scripts/check_write_scope_diff.py" <package> --path "<project-root>" --ledger <ledger_id>`
7. 对接与测试（按门禁生成）：
   - （可选，FULLSTACK）阶段 F/G：可提前生成单端验收台账：`python "<path-to-skill>/scripts/continue_package.py" <package> --path "<project-root>" --select test_frontend,test_backend --apply`
   - 阶段 G（仅 FULLSTACK）：前端静态页 + 后端实现都完成后：`python "<path-to-skill>/scripts/advance_phase.py" <package> --path "<project-root>" --to G`
   - 阶段 H：最后验收：`python "<path-to-skill>/scripts/advance_phase.py" <package> --path "<project-root>" --to H`（FULLSTACK=联调验收；单端 intent=单端验收）
8. （可选）阶段4：总验收审查（显式要求才生成）：
   - 门禁：阶段3（测试验收台账）完成后才允许启用
   - 生成方式：`python "<path-to-skill>/scripts/continue_package.py" <package> --path "<project-root>" --select final_review --apply`（对应模块：`meta/final-review`）

### 2.1 维护脚本（新增）

- 列出方案包与进度汇总：`python "<path-to-skill>/scripts/list_packages.py" --path "<project-root>"`
- 阶段推进（phase + requirement_score + 自动生成对接/测试模块）：`python "<path-to-skill>/scripts/advance_phase.py" --help`
- （可选）生成 data SSOT 草稿（仍需你确认）：`python "<path-to-skill>/scripts/draft_ssot.py" <package> --path "<project-root>"`（默认 dry-run；`--apply --yes` 才写入；可选：`--ask` 追问表级动作，可叠加 `--ask-default-recommended` 回车采用推荐值；`--strict` 严格检查 schema-migration；`--recommend prompt|heuristic` 为本地提示词规则推理）
- （可选）从 PRD 快速生成 `HA_REQ_LIST` 草稿（四期 requirements）：`python "<path-to-skill>/scripts/draft_ssot.py" <package> --path "<project-root>" --target requirements`（默认 dry-run；无 TTY/自动化需 `--yes`；写入需 `--apply`，仅更新 `tracks/product/requirement-source.md` 的 `HA_REQ_LIST` 区块并备份）
- （可选，TREE）同包内智能拆分：`python "<path-to-skill>/scripts/continue_package.py" <package> --path "<project-root>" --smart-split-tree <task_node_id>`（默认 dry-run；`--apply --yes` 才写入；`--recommend prompt|heuristic`，其中 `prompt` 会先读取 SSOT 真相源再推理拆分；不依赖外部接口）
- （可选，增强）创建子方案包（可多级）：`python "<path-to-skill>/scripts/create_subpackage.py" <child_feature> --path "<project-root>" --parent-package <package> --parent-task-node-id <task_node_id> --parent-ledger-id <ledger_id>`（默认 dry-run；`--apply --yes` 才写入）
- 绑定一致性自检（临时目录执行）：`python "<path-to-skill>/scripts/check_bindings.py" --all-modes`
- write_scope 越界阻断：`python "<path-to-skill>/scripts/check_write_scope_diff.py" <package> --path "<project-root>" --ledger <ledger_id>`
- 技能联动配置（可叠加）：编辑 `references/skill-bindings.toml`，然后运行 `python "<path-to-skill>/scripts/harden_package.py" <package> --path "<project-root>"` 刷新方案包内的“技能联动（自动）”区块
- 知识库初始化/备份/扫描（纯文件操作）：`python "<path-to-skill>/scripts/upgradewiki.py" --init/--backup/--scan --path "<project-root>"`

### 2.2 绑定子技能（新增）

- `helloagents-design/SKILL.md`：建包 + SSOT 冻结
- `helloagents-ledger-exec/SKILL.md`：单台账执行（write_scope 门禁 + harden 刷新）
- `helloagents-product/SKILL.md`：产品轨道（requirement-source + PRD）
- `helloagents-ui-designer/SKILL.md`：UI/UX 轨道（原型规范与交互口径）
- `helloagents-test-engineer/SKILL.md`：测试与验收轨道（用例/步骤/放行证据）
- `helloagents-templates/SKILL.md`：模板导航与典型落点说明
- `helloagents-kb/SKILL.md`：知识库（wiki/CHANGELOG/history）初始化与维护
- `helloagents-codex-adapter/SKILL.md`：Codex 宿主适配（core/adapter 解耦）

### 2.3 内置 vendored 能力（按需）

> 说明：主技能名为 `helloagents`（无后缀）。这里的 `helloagents-v9-*` 只是 vendored 子技能的命名空间前缀，用于避免与全局同名技能冲突，并确保配置引用稳定。

- `vendor/helloagents-v9-prd-generator/SKILL.md`：`helloagents-v9-prd-generator`
- `vendor/helloagents-v9-ui-ux-pro-max/SKILL.md`：`helloagents-v9-ui-ux-pro-max`
- `vendor/helloagents-v9-vue-testing-best-practices/SKILL.md`：`helloagents-v9-vue-testing-best-practices`
- `vendor/helloagents-v9-java-springboot-sop/SKILL.md`：`helloagents-v9-java-springboot-sop`
- `vendor/helloagents-v9-review-java-backend-sop/SKILL.md`：`helloagents-v9-review-java-backend-sop`
- `vendor/helloagents-v9-review-general-sop/SKILL.md`：`helloagents-v9-review-general-sop`
- `vendor/helloagents-v9-review-vue-frontend-sop/SKILL.md`：`helloagents-v9-review-vue-frontend-sop`
- `vendor/helloagents-v9-hello-auditkit/SKILL.md`：`helloagents-v9-hello-auditkit`（内置审计工具；与顶层 `hello-auditkit` 同源，避免命名冲突；仅按需使用，不做自动绑定）

## 3. 真相源与文件结构
方案包结构的唯一权威说明：`references/package.md`。

## 4. 使用提示（避免打架）
- 不要让“前端静态页面 / 前端即原型 / 前后端对接”写同一批文件；必须目录级拆分，否则不允许并行拆会话。
- 不要在测试阶段回写 SSOT；测试只能消费已冻结契约并产出证据与放行结论。

## 5. 验证建议（最小回归）
- `python "<path-to-skill>/scripts/create_package.py" --help`
- `python "<path-to-skill>/scripts/validate_package.py" --help`
- （可选）质量门禁：`python "<path-to-skill>/scripts/validate_package.py" <package> --path "<project-root>" --require-finalized --require-quality-gates`
- `python "<path-to-skill>/scripts/harden_package.py" --help`
- `python "<path-to-skill>/scripts/upgradewiki.py" --help`

## 6. References（按需打开）

- 快速开始（从 0 建包到多会话执行）：`README-quickstart.md`
- 二期升级方案（对接分级/TREE/plan-tree/expand-tree/smart-split/create-subpackage）：`../docs/helloagents-v9-二期升级方案/README.md`
- 参考索引：`references/index.md`
- 命令路由：`references/commands.md`
- 方案包结构（唯一权威）：`references/package.md`
- 台账字段与状态（唯一权威）：`references/state.md`
- 写入边界（强制）：`references/write-scope.md`
- 反西瓜六步落点说明：`references/anti-watermelon-6steps.md`
