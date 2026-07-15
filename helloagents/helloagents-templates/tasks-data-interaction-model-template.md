# 数据：Interaction Model（{{FEATURE}}）

- ledger：`ledgers/data/interaction-model/ledger.csv`
- ledger_id：`data/interaction-model`
- depends_on_ledgers：`data/schema-baseline`
- write_scope：`[?]`
- 上游真相源：`tracks/product/requirement-source.md`、`tracks/data/schema-baseline.md`
- 交付物：`tracks/data/interaction-model.md`

## 任务清单
<!-- HA_AUTO:BEGIN task-slice-ledger:v1 -->
> 尚未 harden：请运行 `python "<path-to-skill>/scripts/harden_package.py" <package> --path "<project-root>"`，把本模块的 `ledger_id/task_node_id/write_scope/upstream_freeze_refs` 注入到任务分片。
<!-- HA_AUTO:END task-slice-ledger:v1 -->

### 建议项（手工，可选）
- [ ] 按功能点冻结读写顺序矩阵
- [ ] 冻结事务边界、幂等、补偿策略
- [ ] 冻结状态迁移矩阵
