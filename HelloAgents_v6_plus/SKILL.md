---
name: helloagents_v6_plus
description: HelloAgents_v6_plus（多代理分工增强版 + Plan B lane 并行补丁模式）。当用户提到 v6_plus/多代理/多 CSV lane（前端1/2、后端1/2）/spawn_agents_on_csv/agent jobs/写入包/受控并行写入/方案包 why-how-task/按 CSV 推进与闭环时使用；对齐 Codex CLI multi_agent（monitor、agents.max_depth=1）并提供可回退的并行策略与配置模板。
version: "6.0.3-plus.0"
metadata:
  based_on:
    - HelloAgents_v4
    - HelloAgents_v3
    - HelloAgents_v2
  compatibility: non-invasive
  multi_agent: true
---

# HelloAgents_v6_plus - 多代理分工增强版（含 Plan B lane 并行补丁模式）

> 目标：在不依赖外部 `AGENTS.md` 的前提下，提供“阶段化 + 命令编排 + 输出SSOT + 脚本化基建”的完整工作流能力。

## 设计原则

1. 非侵入：技能本体可独立运行，不要求外部全局提示词才能工作。
2. 真相源优先：用户指令 > 文档/配置 > 代码实现 > 经验。
3. 最小必要：先定位、再精读、再最小改动、再验证。
4. 可恢复：任何阶段可取消、重试、降级、升级。
5. 可脚本化：重复性动作优先走 `scripts/`；脚本不可用或用户禁用时，按 `references/rules/noscript.md` 的手动流程继续（不影响交付）。
6. 可预测：关键门禁/异常输出使用 SSOT 模板，失败可定位、可复现。

## 多代理分工（multi_agent，v6 标准）

- **可用性门禁（强制）**：必须启用 `multi_agent` 且 roles 已配置；否则先完成配置再进入流程（见 `references/multi_agent.md` 与 `examples/`）。
- **默认分工（v6）**：在 `evaluate/analyze/design` 阶段默认自动并行 spawn 只读子代理做评分/收集/决策补齐（`ha_product/ha_reviewer/ha_explorer*/ha_ui_designer` 按阶段启用）；写入默认串行，受控并行写入必须先产出“写入包”并由主代理验收。
- **最新能力对齐（v6）**：配置 `agents.max_depth=1` 限制嵌套；引入 `monitor` 角色处理等待/轮询；批量同构任务优先用 `spawn_agents_on_csv`（如运行模式/版本不支持则回退为“逐个 spawn + wait + 汇总”，详见 `references/multi_agent.md`）。
- **自定义子代理**：通过 `config.toml` 的 `[agents]` 定义 role，并在 spawn 子代理时指定 `agent_type=<role>`（见 `references/multi_agent.md`）。
- **默认自动启用（无需额外提示词）**：只要 `multi_agent` 已启用且 roles 已配置，HelloAgents_v6_plus 会自动启用“只读并行”；并在可用时启用 CSV 扇出（不可用时自动回退到非 jobs 的并行方式）。如需禁用/降并行度，可在提示词中覆写：`HA_MULTI_AGENT=off` 或 `HA_EXPLORER_SLICES=off|2|4`（详见 `references/state.md` 与 `references/multi_agent.md`）。
- **Plan B（lane 并行补丁模式）**：允许多个“lane 子代理”并行实现各自任务，但**主代理独占合入/验收/测试/提交**，用于提升吞吐且降低写冲突与口径漂移风险；详见 `references/plan_b_lane.md`（含 `owner`/多 CSV worklist 约定与 config 模板）。
- **配置模板（用户级）**：`examples/user-config.toml.helloagents_v6_plus.template.toml`（将 roles 配置合并到 `%USERPROFILE%\\.codex\\config.toml`，并复制 `examples/agents/*.toml` 到 `%USERPROFILE%\\.codex\\agents\\helloagents_v6_plus\\`）。
- **一键安装（推荐）**：运行 `python scripts/install_helloagents_v6_plus.py`（或 `pwsh scripts/install_helloagents_v6_plus.ps1` / `cmd /c scripts\\install_helloagents_v6_plus.cmd`）。CMD wrapper 在**不带参数**时会进入交互式菜单（等价于 `--wizard`），可设置“全部子代理 model/思考程度”，也支持单角色覆盖：`--role-model ha_reviewer=gpt-5.3-codex-spark`、`--role-reasoning-effort ha_reviewer=high`。

## 阶段模型

```text
E0 需求评估(evaluate) → A 项目分析(analyze) → D 方案设计(design) → P 开发实施(develop)
                         ↘ T 微调(tweak)
```

- `evaluate/`: 只基于用户输入做需求评分与复杂度判定。
- `analyze/`: 获取项目上下文与影响面分析。
- `design/`: 产出可执行方案包（why/how/task）。
- `develop/`: 按任务清单实施、验证、同步知识库、迁移历史。
- `tweak/`: 小改动直达模式，超范围时自动升级。
- `kb/`: 知识库创建、同步、审计、上下文读取。
- `templates/`: 输出格式和文档模板。

## 脚本化能力（可选但推荐）

> 说明：脚本负责“纯文件/结构化动作”，内容分析与决策仍由 AI 在阶段规则中完成。
> 脚本调用与降级接手约定见：`references/rules/tools.md`；无脚本环境（`SCRIPTS_ENABLED=false`）见：`references/rules/noscript.md`。

- 方案包创建：`scripts/create_package.py`（生成 `why/how/task`）
- 方案包校验：`scripts/validate_package.py`
- 方案包转台账：`scripts/export_plan_to_issues_csv.py`（将 `helloagents/plan/*` 导出为 `issues/*.csv`，默认调用 v6_plus 内置 `helloagents_plan_to_issues_csv.mjs`）
- 方案包迁移：`scripts/migrate_package.py`（`plan/` → `history/`）
- 项目规模统计：`scripts/project_stats.py`（大型项目判定）
- 知识库工具：`scripts/upgradewiki.py`（scan/init/backup/write）

## 模式定义

- `INTERACTIVE`：默认交互模式，每个关键门禁等待用户确认。
- `AUTO_FULL`：全授权连续执行（~auto）。
- `AUTO_PLAN`：执行到方案设计后停止（~plan）。
- `MODE_EXECUTION`：直接执行现有方案包（~exec）。
- `DELIVERY_MODE`：交付模式：`NORMAL`（默认：必须同步知识库）/ `CLOSE_LOOP`（闭环交付：在同步知识库基础上，强制记忆体 + 本地 git commit）；详见 `references/state.md`。

状态变量与切换规则详见：`references/state.md`

## 命令面

- `~auto`：需求评估后连续执行到开发完成。
- `~ship`：闭环交付执行（等价于 `~auto` + `DELIVERY_MODE=CLOSE_LOOP`）。
- `~plan`：需求评估+分析+设计，产出方案包。
- `~plan2csv`：将方案包导出为 `issues/*.csv`（默认最新方案包；可指定包路径）。
- `~exec`：直接执行 `helloagents/plan/` 中已有方案包。
- `~init`：初始化或重建知识库。
- `~upgrade`：升级知识库结构和模板。
- `~clean`：处理遗留方案包。
- `~test`：执行测试。
- `~review`：代码审查。
- `~validate`：校验知识库和方案包。
- `~rollback`：回滚最近变更。
- `~help`：展示命令帮助。

命令细则详见：`references/commands.md`

## 中文意图触发（无需 `~` 命令）

> 用途：当用户不输入 `~plan/~auto` 等命令，仅用中文表达意图时，提供可预测的阶段路由与门禁（默认更保守：只推进到方案包，不自动进入写入业务代码）。

- **只做评估/追问**（不读代码）：如“先评估一下/打分/评审/需求澄清/先别看代码” → `evaluate`
- **需求已确认/不再追问**（强制进入证据/上下文收集）：如“需求已确认/按当前口径继续/需求收口/定稿/不用再追问” → 结束追问循环，直接进入 `analyze`（读取知识库+代码锚点，收敛证据）
- **只出方案包（不改代码）**：如“帮我出方案/生成方案包/写 why-how-task/技术方案（先别实现）” → 等价 `~plan`（`evaluate → analyze → design`），设计阶段结束**强制执行**“方案包硬化 + validate”
- **方案包转 CSV 台账**：如“导出总台账/plan 转 issues csv/生成可执行 csv” → 等价 `~plan2csv`（默认最新方案包，可指定路径）
- **开始实现（写业务代码）**：必须出现明确授权短语“确认开始实现”，或显式命令 `~auto/~ship`；否则默认停在 `~plan`

## 三类“确认/收口”概念（避免混淆）

1. **需求确认**：仅表示“停止追问，进入证据/上下文收集与方案设计”；不等于可执行。
2. **最终收口定稿（执行门禁）**：`why.md` 元信息 `@final_confirm=YES（已收口定稿，仅按此口径执行）`，且 why/how/task 不得存在 `[?]` 等未确认项（见 `validate_package.py --require-finalized`）。
3. **确认开始实现（写业务代码授权）**：INTERACTIVE 模式下进入 `develop` 前必须收到该授权（或同义口令）；`~auto/~ship` 视为已授权。

## 路由规则（先判定再读取）

1. 若用户显式输入 `~` 命令：按 `references/commands.md` 路由。
2. 若为开发请求：先读取 `evaluate/SKILL.md`。
3. `evaluate` 判定为微调：读取 `tweak/SKILL.md`。
4. `evaluate` 判定为轻量迭代/标准开发：读取 `analyze/SKILL.md`。
5. `analyze` 完成后读取 `design/SKILL.md`。
6. `design` 完成并满足门禁后读取 `develop/SKILL.md`。
7. 涉及知识库创建/同步：随时读取 `kb/SKILL.md`。
8. 需要写文档时：读取 `templates/SKILL.md` 与对应模板。

## 关键门禁

- 需求评分门禁：评分 < 8 分默认追问，不进入后续阶段。
- 强确认门禁（INTERACTIVE）：开始写入代码前，必须收到“确认开始实现”（或同义口令）。
- 强确认门禁（AUTO_FULL）：用户显式输入 `~auto/~ship` 视为已授权开始实现；若希望“先确认再落地”，请改用默认交互流程或先 `~plan`。
- 风险门禁：检测到 EHRB（高风险行为）时，强制升级为标准开发。

## 工具协同

工具决策树详见：`references/tooling.md`

- 定位：`code-index`
- 精读：Desktop Commander
- 语义：`mcp-lsp-bridge`
- 改动：Desktop Commander（`edit_block`/`write_file`）
- 验证：测试/构建命令

## 输出规范

统一输出格式 SSOT：`templates/output-format.md`

- 阶段完成/等待确认/取消/错误均使用标准格式。
- 输出必须包含：状态、阶段内容、文件清单、下一步。

## 方案包与知识库约定

- 方案包路径：`helloagents/plan/YYYYMMDDHHMM_<feature>/`
- 历史归档：`helloagents/history/YYYY-MM/YYYYMMDDHHMM_<feature>/`
- 知识库根：`helloagents/`

详情见：`references/package.md` 与 `kb/SKILL.md`

## 最小启动清单

1. 读取本文件完成路由判定。
2. 读取 `evaluate/SKILL.md` 完成需求门禁。
3. 根据判定加载 `tweak` 或 `analyze→design→develop`。
4. 输出遵循 `templates/output-format.md`。
