---
name: helloagents-v9-review-general-sop
description: 用于通用代码总审查（只读风险门禁）。适用于跨模块、跨栈或实现已完成后的统一审查，聚焦安全、正确性、回归风险、可维护性、真相源对齐与文档/契约漂移。默认供 HelloAgents v9 的 ha_reviewer 使用，四段式职责中定位为“风险报告器”，通常消费 `review_packet` 并向 `default` 回传裁决建议；不用于提示词/技能配置审计。
---

# Review General SOP

用于 `ha_reviewer` 的默认总审查技能。

## 何时使用

- 需求评估后的风险预审
- 方案设计后的实现风险审查
- 开发完成后的统一代码审查
- 多文件、多模块、前后端同时改动时的总审查

## 不适用场景

- 提示词、技能、MCP 配置审计：正常路径应直接改用 `hello-auditkit`（优先；若未安装则改用 `helloagents-v9-hello-auditkit`），不应先加载本技能
- 任何写入、跑测试、跑构建、自动修复场景

## 路由护栏

- 正常路径：若审查对象本身是提示词、技能包、MCP 配置、agents 配置、hooks 或 memory 文件，应由上游角色路由层直接命中 `hello-auditkit`（优先）或 `helloagents-v9-hello-auditkit`（兜底），不要先加载 `review-general-sop`。
- 兜底路径：若仍误进入本技能链路，立即停止并明确回传“此场景改用 `hello-auditkit`（优先；若未安装则用 `helloagents-v9-hello-auditkit`），不要继续沿用 `review-general-sop`；后续输出以 `hello-auditkit`（或 `helloagents-v9-hello-auditkit`）报告结构为主，不再套用本技能模板”。
- 若当前环境未安装 `hello-auditkit`：优先改用本包内 vendored `helloagents-v9-hello-auditkit`；仅当两者都不可用时，才明确回传“依赖缺失，无法按专用技能完成提示词/技能审计”，并附最小人工审计清单（入口文件、模板、脚本、引用、示例的一致性检查）；不得伪装成“已完成审计”。

## 栈专审补充

- 若 `review_packet` 已明确后端/Java scope：继续补读 `../helloagents-v9-review-java-backend-sop/SKILL.md`
- 若 `review_packet` 已明确前端/Vue scope：继续补读 `../helloagents-v9-review-vue-frontend-sop/SKILL.md`

## 审查目标

1. 真相源对齐：用户指令、设计文档、代码实现、测试与输出口径是否一致。
2. 安全与边界：鉴权、越权、输入校验、空值、异常路径、敏感数据处理。
3. 正确性：主流程、分支、状态流转、兼容性、幂等性、回滚风险。
4. 回归风险：受影响模块、缺失测试、潜在脆弱点、上线阻断项。
5. 可维护性：复杂度、耦合、重复逻辑、命名清晰度、隐藏副作用。
6. 文档与契约漂移：`tracks/*`、`outputs/*`、配置说明、角色矩阵是否同步。

## 执行规则

- 只读：不写文件、不改代码、不跑命令。
- 角色边界：`ha_reviewer` 在四段式职责模型中只负责风险报告，不负责范围收敛、最终裁决或任何写入。
- 包类型边界：默认只消费 `review_packet`；若收到泛化上下文，也应按审查包理解，不得把自己当成 explorer 或 writer。
- 回传边界：输出只能回到 `default`，不得直接把结论交给 `ha_writer_*` / `ha_lane_*` 执行。
- 证据优先：每条结论都要能回到文件、配置、文档或代码锚点。
- 不做脑补：真相源中没有的事实必须标记为“未确认”。
- 总审查不替代栈专审规则：发现明确的后端或前端深水区问题时，应补读对应栈专审规则并在同一 `ha_reviewer` 回执中体现。

## 建议流程

1. 先确认改动范围与真相源。
2. 再按“安全 → 正确性 → 回归 → 可维护性 → 文档漂移”顺序审查。
3. 每个问题给出严重级别与证据锚点。
4. 若证据不足，明确写出缺失项与建议如何补证。

## 输出口径

> 若当前运行时角色模板要求更丰富的回执字段，必须以角色模板为准；本技能的字段要求应嵌入到该模板中，而不是反过来降级成更短输出。若当前审查已因对象类型切换到 `hello-auditkit` 路径，则本段不再适用，应直接遵循 `hello-auditkit` 的报告结构。

```text
【审查包ID】（若主代理提供 `packet_id`，则原样回传）
【裁决建议】block|warn|pass
【结论】1-3 句
【证据】文件路径/关键词/命中点
【缺失/未确认】（如有）
【风险】low|medium|high
【建议下一步】（可选：可执行建议）
```

## 与执行角色的关系

- 默认绑定给 `ha_reviewer`
- 在四段式职责模型中，`ha_reviewer = 风险报告器`
- 正式交接中优先消费 `review_packet`，并把审查回执交回 `default`
- 产出优先沉淀到 `tracks/acceptance/release-gate.md`
- 不替代后端/前端栈专审规则；当 scope 明确时应叠加对应专审文档
