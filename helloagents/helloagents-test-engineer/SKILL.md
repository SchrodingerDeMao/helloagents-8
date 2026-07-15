---
name: helloagents-test-engineer
description: HelloAgents v9 测试与验收轨道：按 `@delivery_intent` 生成/维护测试用例与步骤（`tracks/test/*`），并用 `ledgers/test/**/ledger.csv` 驱动证据回链与 Release Gate 放行结论（`tracks/acceptance/release-gate.md`）。Use when 你需要编写/完善 `tracks/test/*`、更新 `ledgers/test/**/ledger.csv`，或补齐 Release Gate 的验收证据。
---

# HelloAgents v9 - Test & Acceptance（用例 + 步骤 + 放行）

> 路径约定（强制）：本文示例中的 `<path-to-skill>` 固定指向主技能 `helloagents` 的根目录（包含 `scripts/`、`references/`、`vendor/`、`helloagents-templates/`），例如：`.../skills/helloagents`；不要指向当前子技能目录。

## 目标

- 测试只消费已冻结契约与 SSOT，不得在测试阶段反向改写 SSOT。
- 把“要测什么 / 怎么测 / 如何复现”落盘为：`tracks/test/test-cases.md` 与 `tracks/test/test-procedure.md`。
- 用 `ledgers/test/**/ledger.csv` 维护状态、证据与写入边界（write_scope）。

## 推荐步骤

1) 先确认测试模式（来自 `manifest.md`）
- `FULLSTACK`：默认 `test/integration-acceptance`
- `FRONTEND_ONLY`：默认 `test/frontend-acceptance`
- `BACKEND_ONLY`：默认 `test/backend-acceptance`

2) 补齐测试文档（只写可复现内容）
- `tracks/test/test-cases.md`：逐功能用例（建议包含 traceId / evidence_id）
- `tracks/test/test-procedure.md`：逐步骤执行路径、账号/角色、数据准备与清理

3) 更新台账（执行主源）
- `ledgers/test/**/ledger.csv`：填 `write_scope`、更新 `state/evidence_id/notes`

## 可用内置技能（按需）

- Vue/Vitest/Vue Test Utils/Playwright 测试最佳实践：使用 vendored `helloagents-v9-vue-testing-best-practices`（路径：`<path-to-skill>/vendor/helloagents-v9-vue-testing-best-practices/SKILL.md`）

## 强制门禁

- 开工前需填写 `write_scope`，并通过 `validate_package.py --require-executable` 校验互斥性与语法合法性。

## 验证方式（最小回归）

- `python "<path-to-skill>/scripts/validate_package.py" <package> --path "<project-root>" --require-executable`
- `python "<path-to-skill>/scripts/harden_package.py" <package> --path "<project-root>"`
