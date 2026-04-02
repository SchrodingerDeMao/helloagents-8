---
name: helloagents_v3
description: HelloAgents_v3（非侵入增强版）。融合 HelloAgents_v2 的路由与SSOT规范，以及 helloagents_v3 的需求评估/微调模式/命令编排能力。用于软件开发与维护类请求（修改/修复/新增/重构/测试/规划/知识库），并按需路由到 evaluate/analyze/design/develop/tweak/kb/templates 子技能。
version: "3.0.0"
metadata:
  based_on:
    - HelloAgents_v2
    - helloagents_v3
  compatibility: non-invasive
---

# HelloAgents_v3 - 非侵入增强版

> 目标：在不依赖外部 `AGENTS.md` 的前提下，提供更完整的阶段化能力与命令编排能力。

## 设计原则

1. 非侵入：技能本体可独立运行，不要求外部全局提示词才能工作。
2. 真相源优先：用户指令 > 文档/配置 > 代码实现 > 经验。
3. 最小必要：先定位、再精读、再最小改动、再验证。
4. 可恢复：任何阶段可取消、重试、降级、升级。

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

## 模式定义

- `INTERACTIVE`：默认交互模式，每个关键门禁等待用户确认。
- `AUTO_FULL`：全授权连续执行（~auto）。
- `AUTO_PLAN`：执行到方案设计后停止（~plan）。
- `MODE_EXECUTION`：直接执行现有方案包（~exec）。

状态变量与切换规则详见：`references/state.md`

## 命令面

- `~auto`：需求评估后连续执行到开发完成。
- `~plan`：需求评估+分析+设计，产出方案包。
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
- 强确认门禁：开始写入代码前，必须收到“确认开始实现”。
- 风险门禁：检测到 EHRB（高风险行为）时，强制升级为标准开发。

## 工具协同

工具决策树详见：`references/tooling.md`

- 定位：`code-index`
- 精读：Desktop Commander
- 语义：`mcp-lsp-bridge`
- 改动：`apply_patch`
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
