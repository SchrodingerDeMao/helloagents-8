---
name: helloagents-v9-review-vue-frontend-sop
description: 用于 Vue/前端专审（只读风险门禁）。适用于 Vue 组件、交互可测性、Vitest、Vue Test Utils、Playwright 相关回归风险审查。供 HelloAgents v9 的 `ha_reviewer` 在前端 scope 明确时叠加使用，聚焦审查规则提取，不执行跑测、写入或改码步骤。
---

> 注：这是 HelloAgents v9 内置 vendored 版本，技能名为 `helloagents-v9-review-vue-frontend-sop`，用于避免与全局同名 `review-vue-frontend-sop` 冲突。

# Review Vue Frontend SOP

用于 `ha_reviewer` 在前端 scope 明确时叠加的前端专审技能。

## 何时使用

- 改动面明确集中在 Vue/前端
- 需要审查组件测试策略、交互可测性、异步状态与 UI 回归风险
- 需要检查 Vitest、Vue Test Utils、Playwright 相关测试设计与薄弱点
- 需要补充 `ha_reviewer` 的前端深水区视角

## 不适用场景

- 通用总审查：优先 `review-general-sop`
- 提示词、技能、配置审计：改用 `hello-auditkit`（优先；若未安装则用 `helloagents-v9-hello-auditkit`）
- 直接跑测试、改码、重构：本技能不执行这些步骤

## 审查目标

1. 组件可测性：黑盒测试能力、公开行为、状态切换可观察性。
2. 异步与状态风险：race condition、flushPromises、async setup、teleport、suspense 等边界。
3. 测试策略：单测/E2E 划分是否合理，是否过度依赖快照，mock 是否失真。
4. 回归风险：重构后易碎测试点、组合式函数生命周期问题、Pinia/inject 依赖问题。
5. 可维护性：测试结构、可读性、行为导向断言、避免实现细节耦合。

## 与原始知识来源的关系

本技能吸收 `helloagents-v9-vue-testing-best-practices` 的审查要点，但做了 HelloAgents 只读适配：
- 不执行测试命令
- 不直接生成或修改测试代码
- 只提取“前端专审规则”，输出给主代理或总审查角色消费

## 执行规则

- 只读：不写文件、不改代码、不跑命令。
- 证据优先：每条风险必须给文件锚点或文档锚点。
- 不做脑补：无法从真相源确认时，标记“未确认”。
- 不替代总审查：前端专审结论是补充，不替代 `ha_reviewer` 的 Gate 结论。

## 输出口径

> 若当前运行时角色模板要求 `审查包ID / 裁决建议` 等字段，必须按角色模板回传；本技能至少保证前端专审结论嵌入该模板，而不是输出更短回执。

```text
【审查包ID】（若主代理提供 `packet_id`，则原样回传）
【适用栈】frontend
【裁决建议】block|warn|pass
【结论】1-3 句
【证据】文件路径/关键词/命中点
【缺失/未确认】（如有）
【风险】low|medium|high
【建议下一步】（可选：可执行建议）
```

## 沉淀位置

- 优先沉淀到 `tracks/acceptance/release-gate.md` 的前端风险段落
- 必要时补充引用到 `tracks/frontend/implementation-and-interaction.md`
