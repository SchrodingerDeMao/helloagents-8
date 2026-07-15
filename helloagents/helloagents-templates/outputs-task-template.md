# Task（{{FEATURE}}）

> 本文件为人类总览视图；若 `@execution_master=LEDGER_MASTER`，状态主源为 `ledgers/**/ledger.csv`。
> 自动区块由 `<path-to-skill>/scripts/harden_package.py` 刷新；手工备注请写在自动区块外。

<!-- HA_AUTO:BEGIN package-harden:v1 -->
> 尚未 harden：请运行 `python "<path-to-skill>/scripts/harden_package.py" <package> --path "<project-root>"`
<!-- HA_AUTO:END package-harden:v1 -->

## 自动视图说明（harden 输出）

> 说明：
> - 自动区块以 `ledgers/**/ledger.csv` 为输入生成“人类总览视图”，用于多会话并行执行时的对齐与认领。
> - 三期增强项（例如 wave/并行建议/coverage/TREE 冻结联动摘要）会逐步加入自动区块；若暂未出现，以脚本当前输出为准。

## 手工备注（可选）
- [ ] 记录关键决策与待确认事项（避免写入敏感信息）

## must_haves（目标反推验收约束，手工维护）

> 用途：把“任务完成 ≠ 目标达成”显式化，避免只做出占位符交付物。
>
> 约束：本区块为人工维护区块；默认不放在 `HA_AUTO` 内，避免 harden 覆盖。

```yaml
must_haves:
  truths:
    - [用户视角可观测事实（可测试/可证伪）]
  artifacts:
    - [必须存在的真实交付物（文件路径/说明）]
  key_links:
    - [关键回链：REQ-xxx -> task_node_id -> CASE-xxx -> EVI-xxx]
```
