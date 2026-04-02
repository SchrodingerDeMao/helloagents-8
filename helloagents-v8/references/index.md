# references 导航（HelloAgents_v8）

> 目的：帮助主代理按需读取最小必要文档，而不是一次性把整套资料塞进上下文。

## 1. 使用者入口

> 面向“正常使用 `HelloAgents_v8` 跑 evaluate / analyze / design / develop”的主路径。
> 默认优先看这一组，不必先读维护资料。

### 1.1 最小打开顺序

1. `collaboration-blueprint.md`：理解主代理/子代理协作框架，以及产品/UI/docs/test/reviewer 的默认只读分工。
2. `package.md`：理解方案 C 的 17 条 tracks、阶段化执行视图（阶段 A/B/C/D）、原型轨道、研发文档轨道、execution-packets 轨道、固定顺序门禁（`Pre-mortem → DoD → 契约/追溯矩阵 → UAT → Release Gate → Postmortem`），以及 `document-link-matrix` 这类条件增强轨道。
3. `multi_agent.md`：理解角色分工、并行边界、`write_packet` / `execution-packets/*.md` 映射规则，以及 `prototype_frontend` 由 `ha_prototype_writer` 独占的所有权。
4. `commands.md`：需要命令式推进时再打开。
5. `final-skill-guide.md`：需要快速了解技能整体定位、阶段 A/B/C/D、角色分工与门禁时打开。
6. `scoring.md`：需要解释“阶段评分 vs 最终放行分”时打开。
7. `../README-quickstart.md`：需要给首次接触者一个精简但跟脚本现状一致的说明时打开。
8. `handoff.md` / `memory-protocol.md`：需要正式交接与上下文打包时打开。

### 1.2 统一执行口径（SSOT）

- 状态主源、阶段别名与 `release-gate` 回写边界统一以 `state.md` 为准；其他入口文档只保留最小摘要。

### 1.3 `outputs/task.md` 与 `issues/*.csv` 怎么选

- 默认先看 `outputs/task.md`；需要表格化分派、筛选、跨会话续接时再导出 `issues/*.csv`。
- 导出或同步前，先确认 `outputs/task.md` 已由 `harden_package.py` 注入稳定 `task_node_id`。

### 1.4 推荐阅读顺序（首次接触 / 日常执行 / CSV 执行流）

- 首次接触：`../README-quickstart.md` → `package.md` → `final-skill-guide.md`
- 日常执行：`package.md` → `commands.md` → `multi_agent.md`
- CSV 执行流：`modes/csv-exec.md` → 导出 CSV → 执行单条/多条 issue
- 若不确定走哪条，默认先走“首次接触”。

### 1.5 模式文档

- `modes/default-exec.md`：默认执行模式（`TASK_MASTER`）说明。
- `modes/csv-exec.md`：CSV 执行模式（`CSV_MASTER`）的主入口、脚本、状态源与验证闭环。
- `modes/ledger-exec.md`：`LEDGER_MASTER` 预留说明。

## 2. 维护者入口

> 面向“维护技能自身、查看升级历史、排查剩余 backlog、继续改造脚本/模板”的路径。
> 只有在维护 `HelloAgents_v8` 技能本身时，才建议优先打开这一组。

### 2.1 维护资料

1. `maintenance/README.md`：维护者资料入口；先看这一份再决定是否深入具体升级文档。
2. `maintenance/progressive-disclosure-upgrade.md`：渐进式披露、接口级冻结、双模式 CSV 导出的升级蓝图与已落地对照。
3. `maintenance/progressive-disclosure-work-items.md`：升级拆单、当前完成度与剩余 backlog。
4. `host-adapter.md`：core（产品）与宿主适配（adapter）边界与能力契约；用于产品化发布与避免口径漂移。
5. `state.md` / `tooling.md` / `rules/*`：需要调试旧流程、检查工具行为或排查维护细节时打开。

## 3. 核心 SSOT

| 文件 | 作用 |
| --- | --- |
| `state.md` | 统一执行口径 SSOT：无原型阶段别名、`@status_sync_mode` 枚举、`@status_sync_backwrite_release_gate` 当前语义、`ledger` 预留模式 |
| `package.md` | 方案 C 方案包结构、17 条 tracks、条件增强轨道、阶段化执行视图、`outputs/task.md` 多级编号规则（`3.1.2.x` / `3.1.3.x.x`）与进入开发门禁 |
| `multi_agent.md` | 多代理角色、owner matrix、`write_packet` / `execution-packets/*.md` 映射、`prototype_frontend` 专属 writer 边界，以及阶段 C/D 的并行与验收链路 |
| `collaboration-blueprint.md` | 协作蓝图、默认只读标准角色、阶段 A/B/C/D 切换、失败回流 |
| `handoff.md` | `scope/review/write` 三类正式交接包 |

## 4. 阶段说明

| 文件 | 作用 |
| --- | --- |
| `../helloagents-v8-evaluate/SKILL.md` | 需求评估与是否进入方案 C |
| `../helloagents-v8-analyze/SKILL.md` | 项目真相源、影响面、证据锚点与技术风险收敛 |
| `../helloagents-v8-design/SKILL.md` | 阶段 A（需求澄清、文档先行与方案冻结）+ 阶段 B（原型专项澄清/冻结/放行，按需）+ harden/validate |
| `../helloagents-v8-develop/SKILL.md` | 阶段 C（以 `owner-matrix.md` + 对应 `execution-packets/*.md` 组织并行写入；`outputs/task.md` 任务节点仍优先按接口级矩阵生成）+ 阶段 D（主代理联调、测试与验收） |
| `../helloagents-v8-kb/SKILL.md` | 知识库初始化、升级、同步与结构校验 |
| `../helloagents-v8-tweak/SKILL.md` | 小改快修与升级条件 |

## 5. 配置与示例

| 文件 | 作用 |
| --- | --- |
| `../../helloagents-v8-codex-adapter/examples/codex-config-multi-agent.example.toml` | 项目级 / 用户级 multi_agent 参考配置（Codex 宿主适配） |
| `../../helloagents-v8-codex-adapter/examples/user-config.toml.helloagents_v8.template.toml` | 用户级配置模板（Codex 宿主适配） |
| `../../helloagents-v8-codex-adapter/examples/agents/*.toml` | 各角色职责与 developer instructions 示例（Codex 宿主适配） |
| `../examples/status-sync-fixture-workspace/README.md` | task / CSV 状态同步最小回归样例入口 |

## 6. 模板与脚本

| 文件 | 作用 |
| --- | --- |
| `../helloagents-v8-templates/*.md` | 方案包、wiki、输出模板 |
| `../helloagents-v8-templates/planv2-track-implementation-document-link-matrix-template.md` | `document-link-matrix` 条件增强轨道模板入口 |
| `../scripts/create_package.py` | 生成方案包骨架；支持默认写入渐进式披露元信息与接口级骨架开关，可用 `--include-document-link-matrix` 预创建回链矩阵 |
| `../scripts/harden_package.py` | 由 tracks 生成 outputs；接口模式下优先按 `interface_id` 生成 `outputs/task.md` |
| `../scripts/validate_package.py` | 校验方案包结构与门禁；会额外输出 `progressive_contract` 覆盖率指标，并支持 `--issues-csv` 做状态同步字段校验 |
| `../scripts/export_plan_to_issues_csv.py` | v8 内置 CSV 导出入口，封装 `helloagents_plan_to_issues_csv.mjs`；会导出 `task_node_id`、状态快照与同步批次字段 |
| `../scripts/helloagents_plan_to_issues_csv.mjs` | 方案包导出台账；按 manifest 自动在 `task_headings / interface_matrix` 双模式间切换 |
| `../scripts/sync_task_and_csv_status.py` | 显式同步 `task -> csv`、`csv -> task`，以及 `csv -> release-gate --dry-run` 预演（仅适用于 v2 `outputs/task.md`） |
| `../scripts/list_packages.py` | 列出方案包 |
| `maintenance/README.md` | 维护者资料入口；汇总升级蓝图、升级拆单、当前完成度与剩余 backlog |
| `maintenance/progressive-disclosure-upgrade.md` | `HelloAgents_v8` 渐进式披露、接口级冻结与并行开发升级蓝图 + 当前已落地行为对照 |
| `maintenance/progressive-disclosure-work-items.md` | 按模板/脚本拆分的升级实施任务清单与当前完成度 |

## 7. 使用建议

- 先看 `package.md` 再进 `design`，先锁定阶段 A（需求澄清、文档先行与方案冻结）；涉及高保真原型时，再优先核对 `tracks/ui/prototype-delivery.md` 是否进入阶段 B。
- 需要并行开发时，先看 `multi_agent.md`，确认 `ha_docs_writer` / `ha_test_engineer` 的只读职责与 `prototype_frontend` 写入边界；只有阶段 A/B 放行后才进入阶段 C，不要直接开写。
- 若当前方案包新增了真相源、DB 实物入口、执行入口或复杂依赖传播，先补 `tracks/implementation/document-link-matrix.md`，再推进 harden/validate。
- 需要调试旧流程时，再读 `state.md`、`tooling.md`、`rules/*`。
