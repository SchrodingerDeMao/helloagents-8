---
name: helloagents-product
description: HelloAgents v9 产品轨道：冻结需求真相源与 PRD（`tracks/product/requirement-source.md`、`tracks/product/prd.md`），并按需补齐流程图（`tracks/product/business-flow.mmd`、`tracks/ux/interaction-flow.mmd`）。Use when 你需要编写/完善 `tracks/product/*` 与 `tracks/ux/*`，并确保下游模块只消费 SSOT。
---

# HelloAgents v9 - Product（需求真相源 + PRD）

> 路径约定（强制）：本文示例中的 `<path-to-skill>` 固定指向主技能 `helloagents` 的根目录（包含 `scripts/`、`references/`、`vendor/`、`helloagents-templates/`），例如：`.../skills/helloagents`；不要指向当前子技能目录。

## 目标

- 把需求上游事实落盘为 `tracks/product/requirement-source.md`（可被多会话消费）。
- 基于 requirement-source 整理并冻结 `tracks/product/prd.md`（产品视角口径）。
- 需要时补齐 `tracks/product/business-flow.mmd` 与 `tracks/ux/interaction-flow.mmd`。

## 推荐步骤（按 SSOT 顺序）

1) 先冻结 requirement-source（只写事实与约定，不写实现）
- `tracks/product/requirement-source.md`

2) 再冻结 PRD（必须引用 requirement-source）
- `tracks/product/prd.md`

3) 如需流程图（可选）
- `tracks/product/business-flow.mmd`
- `tracks/ux/interaction-flow.mmd`

## 可用内置技能（推荐）

- PRD 生成/补齐：使用 vendored `helloagents-v9-prd-generator`（路径：`<path-to-skill>/vendor/helloagents-v9-prd-generator/SKILL.md`），把产出粘贴到 `tracks/product/prd.md` 的对应章节。

## 强制约束

- 禁止脑补：信息缺失用 `[?]` 标记，并写清“下一步确认方式”。
- requirement-source 变化属于 SSOT 变更：必须告知主控会话触发下游失效重生成（harden + 相关台账回滚/重跑）。

## 验证方式（最小回归）

- `python "<path-to-skill>/scripts/validate_package.py" <package> --path "<project-root>"`
