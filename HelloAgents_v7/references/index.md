# references 导航（HelloAgents_v7）

> 目的：提供“按需打开”的引用索引，避免一次性加载全部 `references/`、`examples/`、`templates/` 造成上下文污染。
>
> 兼容说明：技能 frontmatter 名称已收口为 `helloagents-v7`；目录名、安装路径与示例文件仍保留 `HelloAgents_v7` / `helloagents_v7` 以兼容现有脚本与配置。

## 0. 最小打开顺序

1. `collaboration-blueprint.md`：先确认四段式职责模型、阶段门禁与失败回流。
2. `handoff.md`：需要跨角色交接时，确认三种正式包和 HOF 事件。
3. `memory-protocol.md`：需要打包“已确认事实 / 冻结口径 / 未决项 / 决策”时打开。
4. `multi_agent.md`：需要启用、排障或调优并行策略时打开。
5. `commands.md` / `package.md`：进入命令路由、方案包产出或执行阶段时按需打开。

## 1. 协议 SSOT（强制）

> 当前协作基线：`default = 调度中心 + 裁决中心`、`explorer = 范围收敛`、`reviewer = 风险报告器`、`writer/lane = 唯一写入执行者`。
>
> 其中“职责矩阵 + 门禁 + 失败回流”以 `collaboration-blueprint.md` 为 SSOT；其他文档只做摘要或场景化展开。

| 文件 | 何时打开 | 你将得到什么 |
| --- | --- | --- |
| `collaboration-blueprint.md` | 需要确认端到端链路、角色职责、门禁与失败回流 | 全链路流程图 + 四段式职责矩阵 + 门禁 / 回流 |
| `handoff.md` | 需要做跨角色交接（尤其是 lane / 写入包 / 测试守门） | `scope_packet / review_packet / write_packet` + HOF 事件 + 门禁 / 回流 |
| `memory-protocol.md` | 需要收敛“已确认事实 / 冻结口径 / 未决项 / 决策” | `Context Pack v1` 结构、`handoff_payload` 与正式包的关系、禁止项 |

## 2. 多代理与并行

| 文件 | 何时打开 | 你将得到什么 |
| --- | --- | --- |
| `multi_agent.md` | 需要启用 / 排障 `multi_agent`，或制定并行分层 / 受控写入策略 | 门禁、角色映射、slice 分片、输出契约 |
| `plan_b_lane.md` | 需要提升实现吞吐并避免写冲突 | SSOT vs worklist、owner / lane 约定、主代理验收流程 |
| `tooling.md` | 需要明确“用什么工具做什么”与并行边界 | `code-index` / Desktop Commander / LSP / 测试串行门禁 |
| `state.md` | 需要理解 / 重置流程状态变量 | `WORKFLOW` / `CURRENT_STAGE` / 开关解释 |

## 3. 方案包与台账

| 文件 | 何时打开 | 你将得到什么 |
| --- | --- | --- |
| `package.md` | 需要理解 plan v1 / v2 目录结构、归档策略与输出位置 | 方案包 / 历史归档 / 知识库落点约定 |
| `scoring.md` | 需求评分 / 方案评分要可复现 | 评分卡与封顶规则（避免“感觉分”） |
| `decision-id.md` | 需要记录关键取舍并可追溯 | 决策 ID 规范与引用方式 |

## 4. 命令与发布

| 文件 | 何时打开 | 你将得到什么 |
| --- | --- | --- |
| `commands.md` | 使用 `~auto / ~plan / ~exec` 等命令或排障路由 | 命令语义与阶段映射 |
| `commit.md` | 需要闭环交付（commit / 回滚 / 变更记录） | commit 规则与建议粒度 |
| `functions/commit.md` | 需要把 commit 动作脚本化 / 函数化 | commit 相关函数约定 |

## 5. 规则与降级

| 文件 | 何时打开 | 你将得到什么 |
| --- | --- | --- |
| `rules/tools.md` | 需要调用脚本、输出回执、决定是否降级接手 | `ExecutionReport` 规范与门禁 |
| `rules/noscript.md` | 用户禁用脚本或脚本不可用 | 手动流程（保持可交付） |
| `rules/scaling.md` | 大型项目需要分批读取 / 分片策略 | 规模化读取与风险控制 |

## 6. 知识库与模板

| 文件 | 何时打开 | 你将得到什么 |
| --- | --- | --- |
| `services/knowledge.md` | 需要创建、读取、同步 `helloagents/wiki/*` | 知识库服务约定与触发规则 |
| `services/templates.md` | 需要选择模板、避免模板不一致 | 模板服务约定与存在性检查 |
| `../templates/output-format.md` | 需要统一对话输出格式 | 标准回复骨架 |
| `../templates/*.md` | 需要精确选择某一种方案包 / wiki / tracks 模板 | 当前技能的可复用模板资产层 |

## 7. 示例与资产
| 文件 | 何时打开 | 你将得到什么 |
| --- | --- | --- |
| `../examples/quick-flow-example.md` | 需要快速建立“从评估到交付”的整链路心智模型 | 一条完整但轻量的协作样例 |
| `../examples/codex-config-multi-agent.example.toml` | 需要仓库级 / 示例级 `multi_agent` 配置片段 | 角色声明、配置入口、说明样例 |
| `../examples/user-config.toml.helloagents_v7.template.toml` | 需要用户级 `config.toml` 合并片段 | 用户本机接入模板 + agent 路径映射 |
| `../assets/README.md` | 需要了解 `assets/` 与 `templates/` 的边界 | 可复用资产层说明与后续扩展约定 |

## 8. UX/UI

| 文件 | 何时打开 | 你将得到什么 |
| --- | --- | --- |
| `ui_ux.md` | 需求涉及页面、交互、视觉、状态设计或心智负担 | UX/UI 对齐点、状态清单与建议口径 |
