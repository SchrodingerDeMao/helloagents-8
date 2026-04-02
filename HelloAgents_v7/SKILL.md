---
name: helloagents-v7
description: 多代理开发编排与方案包闭环：支持 `evaluate → analyze → design → develop`、`why/how/task`、`issues/*.csv`、`spawn_agents_on_csv`、受控并行写入与 Plan B lane。Use when 需要主代理统一裁决，并行收敛范围、风险与验收口径，再完成实现、测试、SSOT 更新与跨会话推进。
version: "6.0.3-plus.0"
metadata:
  short-description: 多代理编排 + 方案包闭环
  based_on:
    - HelloAgents_v4
    - HelloAgents_v3
    - HelloAgents_v2
  compatibility: non-invasive
  multi_agent: true
---

# HelloAgents_v7 - 多代理分工增强版（含 Plan B lane 并行补丁模式）

> 目标：在不依赖外部 `AGENTS.md` 的前提下，提供“阶段化 + 命令编排 + 输出 SSOT + 脚本化基建”的完整工作流能力。
>
> 兼容说明：为对齐 `agent-skills-standard`，frontmatter 的技能名改为 `helloagents-v7`；目录名、脚本名和 agent 安装路径仍保留 `HelloAgents_v7` / `helloagents_v7`，以兼容现有示例与安装脚本。

## 何时使用

- 你希望按固定阶段推进：`evaluate → analyze → design → develop`，或在小改动时先走 `tweak` 再决定是否升级。
- 你希望充分利用多代理并行：主代理负责调度与裁决，`explorer` 收敛范围，`reviewer` 输出风险，`writer/lane` 受控写入。
- 你需要 `why/how/task` 方案包、`issues/*.csv` 台账、知识库与记忆体来支撑跨会话推进与闭环交付。
- 你需要 `spawn_agents_on_csv`、写入包、Plan B lane 这类并发机制，但又要避免并行写入打架。

## 何时不使用

- 仅需要单次回答、纯知识问答或轻量脑暴，不涉及落盘产物与可验证交付。
- 用户明确要求“单代理 / 不要子代理”，且你不需要方案包、台账或 SSOT 同步。
- 任务只是通用脚本小修补，且不需要 HelloAgents 的阶段门禁、交接协议与知识库闭环。

## 输入

- 用户需求与约束：范围、验收、风险、时间、权限、是否允许自动执行。
- 项目真相源：文档、配置、代码、测试、已有方案包与知识库。
- 环境能力：是否启用 `multi_agent`、是否已配置 roles、是否允许脚本运行。

## 输出

- 对话输出：遵循 `templates/output-format.md`，至少包含状态、阶段内容、文件清单、下一步。
- 落盘产物：按阶段输出 `why/how/task`、`issues/*.csv`、`helloagents/wiki/*`、`CHANGELOG`、记忆体等。
- 协作产物：`scope_packet`、`review_packet`、`write_packet` 与对应证据锚点。

## 快速入口

- 首次进入或忘记打开顺序：先看 `references/index.md`。
- 需要确认四段式职责模型、门禁与失败回流：看 `references/collaboration-blueprint.md`。
- 需要做跨角色交接：看 `references/handoff.md` 与 `references/memory-protocol.md`。
- 需要快速建立“整条链路怎么跑”的心智模型：看 `examples/quick-flow-example.md`。
- 需要接入多代理配置：看 `examples/codex-config-multi-agent.example.toml` 与 `examples/user-config.toml.helloagents_v7.template.toml`。
- 需要统一回复格式或落盘模板：看 `templates/output-format.md` 与 `templates/` 下对应模板。

## 工作流

1. **路由**：根据 `~plan/~auto/~ship/~exec` 等命令，或根据中文意图进入 `evaluate / analyze / design / develop / tweak`。
2. **评估**：`evaluate` 只基于用户输入做评分、追问与复杂度判定；默认不读代码。
3. **分析**：`analyze` 收敛上下文与证据锚点；默认只读并行，优先让 `explorer` 做范围收敛。
4. **设计**：`design` 产出 `why/how/task`；需要并行补齐时，让 `reviewer / product / ui / docs / test` 输出各自只读建议。
5. **实施**：`develop` 由主代理统一裁决、合入、测试、提交与 SSOT 更新；受控并行写入必须先产出 `write_packet`。
6. **闭环**：按交付模式同步知识库、记忆体、变更记录，并把方案包迁移到历史目录。

## 四段式职责摘要

- `default`：调度中心 + 裁决中心；统一收口、分派、验收、测试与 SSOT 更新。
- `ha_explorer_*`：范围收敛；输出入口、引用分布、关键链路与证据锚点，不做写入。
- `ha_reviewer*`：风险报告器；只做安全、正确性、回归与阻断建议，不代替主代理做最终裁决。
- `ha_writer_* / ha_lane_*`：唯一写入执行者；只能按写入包或 lane worklist 落地，不扩范围、不跑测试。

> 详细职责矩阵、阶段门禁与失败回流以 `references/collaboration-blueprint.md` 为 SSOT；本文件只保留最小摘要。

## 命令与路由摘要
- 常用命令：`~plan`、`~plan2csv`、`~auto`、`~ship`、`~exec`、`~init`、`~upgrade`、`~validate`、`~review`、`~test`、`~rollback`、`~help`。
- 中文意图默认更保守：通常只推进到方案包；进入业务代码写入前，必须收到“确认开始实现”或显式 `~auto/~ship`。
- 完整命令语义、阶段映射与状态变量说明见 `references/commands.md` 与 `references/state.md`。

## 脚本与示例使用规则

- 运行脚本前先看 `--help`：例如先执行 `python scripts/install_helloagents_v7.py --help`、`python scripts/validate_package.py --help`。
- 把 `scripts/` 视为黑盒稳定入口；除非排障，否则不要把脚本源码全文读入上下文。
- `examples/` 是现成 recipe：需要配置接入、快速流程样例或最小复制片段时再打开，不要一次性全读。
- `templates/` 是当前技能的可复用模板资产层；仅加载当前任务所需模板，不要把全部模板塞进上下文。
- 若脚本不可用或用户禁用脚本，按 `references/rules/noscript.md` 的手动流程继续，不能因此中断交付。

## 验证

- 多代理可用性：核对 `references/multi_agent.md` 的启用门禁，例如 `[features].multi_agent = true`、`[agents].max_depth = 1`、roles 已配置。
- 安装入口可用性：运行 `python scripts/install_helloagents_v7.py --help`（或 `pwsh scripts/install_helloagents_v7.ps1 -?`）确认安装脚本入口存在。
- 方案包可执行：使用 `python scripts/validate_package.py --help` 和实际校验命令验证输出结构、收口状态与门禁。
- 配置示例可追溯：核对 `examples/agents/*.toml`、`examples/codex-config-multi-agent.example.toml`、`examples/user-config.toml.helloagents_v7.template.toml` 是否与当前角色口径一致。

## 安全与护栏

- 真相源优先：用户指令 > 协议文档 > 代码 / 回执 > 经验；事实性信息必须可追溯到证据锚点。
- 并行边界：默认只读并行；测试、构建、回归命令只允许主代理串行执行；共享契约与 SSOT 不得交给子代理擅自改写。
- 写入门禁：只有 `default` 或已获授权且文件所有权明确的 `ha_writer_* / ha_lane_*` 可以写入。
- 交接协议：任何跨角色交接都必须遵循 `references/handoff.md`，并附带证据锚点、失败回流点和待确认项。
- 失败回流：评分失败回 `evaluate`，证据不足回 `analyze`，方案未收口回 `design`，测试失败回 `develop` 或必要时回 `design`。

## 参考资料

- 总导航：`references/index.md`
- 协议 SSOT：`references/collaboration-blueprint.md`、`references/handoff.md`、`references/memory-protocol.md`
- 多代理与并行：`references/multi_agent.md`、`references/plan_b_lane.md`、`references/tooling.md`、`references/state.md`
- 方案包与命令：`references/package.md`、`references/commands.md`、`references/scoring.md`
- 规则与降级：`references/rules/tools.md`、`references/rules/noscript.md`、`references/rules/scaling.md`
- 示例与模板：`examples/quick-flow-example.md`、`templates/output-format.md`
