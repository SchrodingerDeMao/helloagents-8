---
name: helloagents-v8-analyze
description: 项目分析与证据收敛阶段：完成上下文获取、影响面分析、关键链路定位与技术风险识别。Use when 需要为默认 `plan_v2` 方案包（`manifest + tracks + outputs`）补齐项目真相源和证据锚点，并为后续阶段 A/B/C/D 提供可执行输入；仅 `helloagents/plan/*/{why,how,task}.md` 属于 v1 兼容路径。
---

# 项目分析（Analyze）

> 阶段别名与状态主源：统一以 `../references/state.md` 的“统一执行口径（SSOT）”章节为准。此处只保留最小摘要：若 `prototype_intent=NOT_REQUIRED`，后续完整口径中的“阶段 C / 阶段 D”应按裁剪视图理解为“阶段 B / 阶段 C”。

## 目标

- 获取任务所需最小项目上下文。
- 输出可执行的技术边界与风险列表。
- 为后续 `design` 阶段完成阶段 A/B、以及 `develop` 阶段进入阶段 C/D（无原型时对应裁剪后的阶段 B/C）提供足够的真相源与证据锚点。

## 前置条件

- `evaluate` 已完成并判定进入 `LIGHT` 或 `STANDARD`。

## 执行步骤

1. 知识库状态检查
   - 若知识库缺失，标记问题并按需触发 `../helloagents-v8-kb/SKILL.md`（建议先 `~init` 建好结构）。

2. 项目规模判定（可选但推荐）
   - 按 `../references/rules/tools.md` 的脚本调用规范运行 `../scripts/project_stats.py`。
   - 若 `SCRIPTS_ENABLED=false`：按 `../references/rules/noscript.md#8-手动规模判定` 保守判定并启用分批策略。
   - 若脚本不可用但尚未获得“允许无脚本降级/允许手工流程”的明确授权：先停止并回传错误/排错建议，不得自动切到 `noscript`。
   - 若判定为大型项目：按 `../references/rules/scaling.md` 启用分批读取策略。

3. 上下文获取
   - 优先读取知识库核心文档（`helloagents/project.md`、`helloagents/wiki/overview.md`、`helloagents/wiki/arch.md`）。
   - 信息不足时再扫描代码库；大型项目遵循分批策略。

4. 影响面定位
   - multi_agent 只读并行（v8 默认自动启用）：除非用户显式禁用（例如：`HA_MULTI_AGENT=off` 或口头“单代理/不要子代理”），在已确认 `multi_agent` 可用且 roles 已配置时，主代理必须并行收敛“入口/锚点/引用分布定位”，并汇总定稿。
     - 角色口径固定：`default` 是调度中心 + 裁决中心；`ha_explorer_*` 是范围收敛；本阶段 explorer 不做风险定级，不做写入决策。
     - explorer 分片数量默认 **2~4**；若用户显式指定 `HA_EXPLORER_SLICES=2|4|off`，按其覆盖（`off` 仅关闭 explorer 分片，不影响 reviewer/product/ui 等只读并行）。
     - 第 1 轮（快速锚点核验，v8 标准）：主代理优先生成 slice CSV，并通过宿主提供的**批量扇出**能力批量启动 `ha_explorer_fast`，只做“锚点存在性核验/关键词命中/引用分布”；若当前环境不支持批量扇出，则退回“逐个启动子代理”的并行方式。禁止把工具可用性差异误写成流程口径差异。（core/adapter 能力映射见：`../references/host-adapter.md`）
       - slice 模板与 scope 收敛规则：见 `../references/multi_agent.md#3.3`（默认 BACKEND/FRONTEND/DB/DOCS_CONFIG，上限=4）。
     - 第 2 轮（按需深挖调用链）：仅当第 1 轮后 scope 仍未收敛、且由主代理明确裁决需要扩展时，才再 spawn 1-2 个 `ha_explorer_deep` 深挖 1-2 条关键路径；输出仍以“证据锚点”为主，避免长篇过程日志。
     - 若子代理启动/回传失败：视为 multi_agent 环境异常，停止并输出排错步骤。
   - 使用 `code-index` 定位相关文件、符号、调用点（初始化流程见 `../references/tooling.md`）。
   - 形成“必改/可选/不改”边界，并给出最小验证路径。
   - 跨端影响面判定（前端确认门禁）
     - 目标：判断本次“后端改动”是否影响任一前端（Web/UniApp/其它客户端）的展示/交互/口径。
     - 输出：给出 `frontendImpact = none|possible|yes`，并附 1-3 条依据（写入分析结论）。
     - 若 `frontendImpact in (possible, yes)`：补充“心智负担”评审要点（1-3条），优先从用户视角描述复杂度来源；如发现复杂度主要由后端契约/约束导致，标注“可在后端消解”的候选改动点。
     - 判定启发式（最小必要，避免脑补）：
       - `yes`：需求/变更点明确包含页面/交互/文案/字段展示/表单校验/权限可见性/菜单路由；或接口/字段变更属于前端直接消费（列表/详情/表单）。
       - `possible`：仅改后端但涉及接口字段含义/单位/舍入、枚举/状态、错误码/错误提示、权限点、校验规则、排序/分页/过滤等，可能需要前端同步。
       - `none`：纯后端内部能力（Job/定时/存储/日志/监控/离线脚本）且无对外契约变化。
     - 证据优先（能查就别猜）：
       - 若已知接口路径/权限点/关键字段名：优先用 `code-index` 在前端代码中检索引用（命中即为强证据，`frontendImpact` 通常至少为 `possible`，多数场景可直接判为 `yes`）。
     - 覆盖规则（用户意图优先）：
       - 若用户显式 `UI=on`：至少为 `possible`。
       - 若用户显式 `UI=off`：默认可按 `none` 处理；但若出现明显 `yes/possible` 信号，必须提示风险并询问是否仍按 `UI=off` 执行。
     - 不确定时的处理：
       - 若无法在 `possible` 与 `none` 之间判断：使用 `../helloagents-v8-templates/output-format.md#G6.4` 向用户确认“是否需要前端口径/展示同步”。
       - AUTO/闭环模式（`~auto/~ship`）下若无人可确认：默认按 `possible` 处理（更保守，避免漏同步）；`~exec` 属于 develop 执行模式，不归类为 AUTO。

5. 风险识别
   - 技术风险、兼容性风险、性能风险、安全风险。
   - 标注是否触发 EHRB 额外门禁。

6. 复杂度复核（初判 → 复核）
   - 输入：`evaluate` 阶段的复杂度初判（`TWEAK|LIGHT|STANDARD`）。
   - 目标：结合本阶段新发现的“影响面/依赖/风险/跨端”信息，复核是否需要升级复杂度。
   - 复核启发式（最小必要，避免脑补）：满足任一条件通常应升级为 `STANDARD`：
     - 跨模块/跨目录影响面明显扩大（多个核心链路/多入口）
     - 前后端联动或影响任一客户端展示口径（`frontendImpact in (possible, yes)`）
     - 出现 EHRB 风险信号（权限/认证/敏感数据/高风险数据操作）
     - 验收口径不清晰，且需要补充方案/回滚/跨角色 UAT / Release Gate 门禁
   - 输出：给出 `complexity_initial` 与 `complexity_review`（可相同或升级），并说明“升级原因”或“保持原因”。

7. 方案输入整理
   - 关键目标
   - 成功标准
   - 技术约束
   - 影响面清单
   - 复杂度（初判/复核）与交付模式建议（NORMAL/CLOSE_LOOP）

## 输出要求

- 使用 `../helloagents-v8-templates/output-format.md`。
- 输出必须包含：
  - 上下文来源（知识库/代码）与规模判定（如执行了统计）
  - 影响面
  - 复杂度（初判/复核）与必要原因说明
  - 主要风险
  - 下一步进入 `design`，并明确设计阶段需完成阶段 A；若需要原型，还需继续完成阶段 B

## 阶段退出条件

- 已形成可用于设计阶段的输入包，足以支撑后续阶段 A（需求澄清、文档先行与方案冻结），并在需要原型时支撑阶段 B（原型专项澄清/冻结/放行）。
- 用户取消或转入问答模式。
