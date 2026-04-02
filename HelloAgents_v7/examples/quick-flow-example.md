# 快速流程示例（multi_agent + jobs 可选 + Plan B 可选）

用户输入：
- 请把登录接口超时问题修复，并补充验证。

前置（强制）：
- 已启用 `multi_agent`，且 roles 已配置（见：`references/multi_agent.md` 与 `examples/codex-config-multi-agent.example.toml`）。

路由结果：
- 四段式职责模型：`default=调度中心+裁决中心`、`explorer=范围收敛`、`reviewer=风险报告器`、`writer/lane=唯一写入执行者`

1. `evaluate`：评分通过，复杂度判定为 `LIGHT`
   - 并行（只读，默认自动）：并行 spawn `ha_product`/`ha_reviewer` 输出“评分建议 + 追问列表”；其中 `ha_reviewer` 只负责风险报告，主代理汇总定稿。
2. `analyze`：定位登录模块与调用链
   - 批量分片（只读，默认自动）：主代理生成 slice CSV，优先用 `spawn_agents_on_csv` 批量扇出 `ha_explorer_fast` 做“入口/引用分布/证据锚点定位”；explorer 只负责范围收敛。若 jobs 不可用则回退为“逐个 spawn + wait”，主代理汇总结论。
   - 深挖（只读，按需）：若 scope 仍未收敛，主代理再 spawn 1-2 个 `ha_explorer_deep` 深挖 1-2 条关键路径。
3. `design`：产出方案包（C1：tracks 落盘 → harden 生成 outputs/why|how|task）
   - 并行（只读，默认自动）：并行 spawn `ha_reviewer` 做风险报告；按需并行 spawn `ha_product`/`ha_ui_designer`/`ha_docs_writer`/`ha_test_engineer` 输出可粘贴到 tracks 的段落；主代理统一写入 tracks 并执行 harden 生成 outputs（子代理不写文件；禁止手工编辑 outputs）。
4. `develop`：实现、测试、同步知识库、迁移历史
   - 默认：主代理独占裁决、合入、测试与回归。
   - 长任务等待/轮询：交给 `monitor` 输出进度摘要。
   - 只读辅助（按需）：可并行 spawn `ha_test_engineer` 复核回归矩阵，spawn `ha_docs_writer` 整理交付说明草稿；主代理决定是否采纳并落盘。
   - 受控并行写入：主代理先产出“写入包”，再并行 spawn `ha_writer_backend`/`ha_writer_frontend` 落地；writer 是唯一写入执行者，主代理逐包验收。
   - Plan B（可选）：若任务可按文件所有权强切分，主代理可将 issue 按 `owner=FE#1/BE#1...` 切分为 lane worklist，并并行 spawn `ha_lane_frontend/ha_lane_backend` 产出补丁；lane 是唯一写入执行者，主代理独占合入/验收/提交（详见 `references/plan_b_lane.md`）。

输出：
- 使用 `templates/output-format.md` 汇总结果
