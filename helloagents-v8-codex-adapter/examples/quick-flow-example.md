# 快速流程示例（multi_agent + jobs 可选 + Plan B 可选）

用户输入：
- 请把登录接口超时问题修复，并补充验证。

前置（强制）：
- 已启用 `multi_agent`，且 roles 已配置（见：`../../helloagents-v8/references/multi_agent.md` 与 `codex-config-multi-agent.example.toml`）。

路由结果：
- 四段式职责模型：`default=调度中心+裁决中心`、`explorer=范围收敛`、`reviewer=风险报告器`、`writer/lane=唯一写入执行者`

1. `evaluate`：评分通过，复杂度判定为 `LIGHT`
   - 并行（只读，默认自动）：默认标准只读角色按阶段触发；此阶段至少并行 spawn `ha_product`/`ha_reviewer` 输出“评分建议 + 追问列表”，若已明确涉及高保真原型、研发文档拆分或固定顺序门禁（Pre-mortem / DoD / 追溯矩阵 / UAT / Release Gate / Postmortem），则同步触发 `ha_ui_designer`/`ha_docs_writer`/`ha_test_engineer`/`ha_prototype_reviewer` 做原型前置、文档骨架与门禁澄清；主代理汇总定稿。
2. `analyze`：定位登录模块与调用链
   - 批量分片（只读，默认自动）：主代理生成 slice CSV，优先用 `spawn_agents_on_csv` 批量扇出 `ha_explorer_fast` 做“入口/引用分布/证据锚点定位”；explorer 只负责范围收敛。若 jobs 不可用则回退为“逐个 spawn + wait”，主代理汇总结论。
   - 深挖（只读，按需）：若 scope 仍未收敛，主代理再 spawn 1-2 个 `ha_explorer_deep` 深挖 1-2 条关键路径。
3. `design`：产出方案包，并冻结阶段 A/B 的执行前置
   - **阶段 A：需求澄清、文档先行与方案冻结**：主代理并行汇总 `ha_product`、`ha_ui_designer`、`ha_docs_writer`、`ha_test_engineer`、`ha_reviewer` 的只读输出，先完成通用需求澄清，再冻结 `prd / business-flow / interaction-flow / frontend / backend / fe-be-contract / test / release-gate`；其中 `prd.md` 必须显式引用 `business-flow.mmd` 与 `interaction-flow.mmd`。
   - **阶段 B：原型专项澄清/冻结/放行（按需）**：创建方案包时主代理必须先确认一次是否设置高保真原型；若设置原型，再继续确认交付物类型/框架同步/原型源码工程目录与交付物导出目录，并由 `ha_prototype_reviewer` 复核交付门禁。
   - 原型落地（受控写入，仍属 design）：仅当已确认设置原型且原型 tracks 已冻结后，主代理才签发 owner=`prototype_frontend` 的 `write_packet`（载体为 `execution-packets/prototype-frontend.md`）给 `ha_prototype_writer` 落地原型工程与导出物；原型验收通过后，才进入正式 develop。
   - 视图生成：`harden_package.py` 基于冻结后的 tracks 生成 `outputs/why|how|task`，其中 `outputs/task.md` 自动裁剪为阶段化执行视图：需要原型时输出 A/B/C/D，不需要原型时输出 A/B/C；并将 `release-gate` 与 `test-cases` 自动展开为多级编号任务（`3.1.2.x` / `3.1.3.x.x`），最细测试用例附带标准执行正文。
   - 无原型阶段别名速查：统一以 `../../helloagents-v8/references/state.md` 的“统一执行口径（SSOT）”章节为准；在无原型场景下，这里沿用的完整四阶段命名里“阶段 C / 阶段 D”应分别按裁剪视图理解为“阶段 B / 阶段 C”。
4. `develop`：实现、测试、同步知识库、迁移历史
   - 前提：阶段 A 已冻结；若方案包已确认设置高保真原型，则阶段 B 也已在 design 阶段完成澄清、交互设计、落地并通过评审。
   - **阶段 C：正式并行开发**：主代理先冻结 `fe-be-contract / owner-matrix / execution-packets / test / release-gate`，再按正式代码 `write_packet`（载体为 `execution-packets/*.md`）并行 spawn `ha_writer_backend`/`ha_writer_frontend` 落地正式代码；writer 是唯一写入执行者，前后端可并行各做各的。
   - **阶段 D：跨角色 UAT、Release Gate 与主代理收口**：主代理独占跨角色 UAT、回归、放行裁决与合入；长任务等待/轮询交给 `monitor` 输出进度摘要；按需并行 spawn `ha_test_engineer` 复核回归矩阵与测试步骤，spawn `ha_docs_writer` 整理交付说明与对接回执，必要时由 `ha_reviewer` 复核通用 release gate。
   - Plan B（可选）：若任务可按文件所有权强切分，主代理可将 issue 先按 canonical `owner=frontend/backend/default/...` 分派，再按需补 `lane_id=FE#1/BE#1...` 切分 lane worklist，并并行 spawn `ha_lane_frontend/ha_lane_backend` 产出补丁；原型轨道默认已在 design 阶段完成，不再在 develop 阶段并行推进（详见 `../../helloagents-v8/references/plan_b_lane.md`）。

输出：
- 使用 `../../helloagents-v8/helloagents-v8-templates/output-format.md` 汇总结果
