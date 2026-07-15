---
name: helloagents-v9-review-java-backend-sop
description: 用于 Java/后端专审（只读风险门禁）。适用于后端改动、Java 类型安全、泛型设计、兼容性与回归风险审查。供 HelloAgents v9 的 `ha_reviewer` 在后端 scope 明确时叠加使用，聚焦审查规则提取，不执行编译、改码、测试或重构步骤。
---

> 注：这是 HelloAgents v9 内置 vendored 版本，技能名为 `helloagents-v9-review-java-backend-sop`，用于避免与全局同名 `review-java-backend-sop` 冲突。

# Review Java Backend SOP

用于 `ha_reviewer` 在后端 scope 明确时叠加的后端专审技能。

## 何时使用

- 改动面明确集中在 Java/后端
- 需要审查类型安全、泛型设计、集合 API 使用
- 需要检查 DTO/VO/Mapper/Service 的兼容性与回归风险
- 需要补充 `ha_reviewer` 的后端深水区视角

## 不适用场景

- 通用总审查：优先 `review-general-sop`
- 提示词、技能、配置审计：改用 `hello-auditkit`（优先；若未安装则用 `helloagents-v9-hello-auditkit`）
- 直接改码、重构、编译、跑测：本技能不执行这些步骤

## 审查目标

1. 类型安全：原始类型、危险转换、泛型擦除误用、未检查告警风险。
2. API 设计：泛型边界、PECS、可读性、可扩展性、兼容性。
3. 正确性：空值、异常路径、集合处理、继承/协变/逆变误用。
4. 回归风险：后端接口返回类型变化、工具类泛型污染、调用方受影响范围。
5. 可维护性：复杂泛型签名、歧义命名、隐式约束未表达。

## 与原始知识来源的关系

本技能吸收 `128-java-generics` 的审查要点，但做了 HelloAgents 只读适配：
- 不执行 `mvn compile`、`mvn clean verify`
- 不执行改码、重构、自动修复
- 只提取“后端专审规则”，输出给主代理或总审查角色消费

## 执行规则

- 只读：不写文件、不改代码、不跑命令。
- 证据优先：每条风险必须给文件锚点或文档锚点。
- 不做脑补：无法从真相源确认时，标记“未确认”。
- 不替代总审查：后端专审结论是补充，不替代 `ha_reviewer` 的 Gate 结论。

## 输出口径

> 若当前运行时角色模板要求 `审查包ID / 裁决建议` 等字段，必须按角色模板回传；本技能至少保证后端专审结论嵌入该模板，而不是输出更短回执。

```text
【审查包ID】（若主代理提供 `packet_id`，则原样回传）
【适用栈】backend
【裁决建议】block|warn|pass
【结论】1-3 句
【证据】文件路径/关键词/命中点
【缺失/未确认】（如有）
【风险】low|medium|high
【建议下一步】（可选：可执行建议）
```

## 沉淀位置

- 优先沉淀到 `tracks/acceptance/release-gate.md` 的后端风险段落
- 必要时补充引用到 `tracks/backend/api-spec.md`
