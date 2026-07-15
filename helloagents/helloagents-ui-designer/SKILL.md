---
name: helloagents-ui-designer
description: HelloAgents v9 UI/UX 轨道：基于 SSOT 生成原型规范/交付说明（`tracks/ui/*`、`tracks/ux/*`），并指导 `@prototype_mode=SEPARATE|FRONTEND_AS_PROTOTYPE|SKIP` 的落地。Use when 你需要编写/完善 `tracks/ui/*`、`tracks/ux/*` 或前端交互口径，并希望复用离线 UI/UX 设计参考库。
---

# HelloAgents v9 - UI/UX（原型规范 + 交互口径）

> 路径约定（强制）：本文示例中的 `<path-to-skill>` 固定指向主技能 `helloagents` 的根目录（包含 `scripts/`、`references/`、`vendor/`、`helloagents-templates/`），例如：`.../skills/helloagents`；不要指向当前子技能目录。

## 前置条件（推荐）

- 已冻结 SSOT：`requirement-source -> prd -> schema-baseline -> interaction-model`
- 从 `manifest.md` 确认原型模式：`@prototype_mode = SEPARATE | FRONTEND_AS_PROTOTYPE | SKIP`

## 推荐步骤

1) 依据 `@prototype_mode` 选择落点
- `SEPARATE`：维护 `tracks/ui/prototype-spec.md` + `tracks/ui/prototype-delivery.md`
- `FRONTEND_AS_PROTOTYPE`：原型语义主要体现在 `tracks/frontend/implementation-and-interaction.md`，`tracks/ui/*` 只保留“前端即原型”的说明与约束
- `SKIP`：不生成/不维护 `tracks/ui/*`

2) 产出原型规范（若启用 UI 模块）
- `tracks/ui/prototype-spec.md`：页面结构、状态、交互（不得新增 SSOT 未定义字段/状态）
- `tracks/ui/prototype-delivery.md`：交付路径、验收方式、变更记录

3) 需要设计系统/色板/字体/动效/无障碍与栈指南时（推荐）
- 使用 vendored `helloagents-v9-ui-ux-pro-max`（路径：`<path-to-skill>/vendor/helloagents-v9-ui-ux-pro-max/SKILL.md`）
- 常用入口：`python "<path-to-skill>/vendor/helloagents-v9-ui-ux-pro-max/scripts/search.py" "<关键词>" --design-system -f markdown`

4) 输出收敛到可消费口径
- `tracks/ui/prototype-spec.md`
- `tracks/ux/interaction-flow.mmd`
- （如启用前端模块）`tracks/frontend/implementation-and-interaction.md`

## 验证方式（最小回归）

- `python "<path-to-skill>/scripts/validate_package.py" <package> --path "<project-root>"`
- `python "<path-to-skill>/scripts/harden_package.py" <package> --path "<project-root>"`
