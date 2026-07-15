# 数据：Schema Baseline（{{FEATURE}}）

- ledger：`ledgers/data/schema-baseline/ledger.csv`
- ledger_id：`data/schema-baseline`
- write_scope：`[?]`（按 `<path-to-skill>/references/write-scope.md` 填写）
- 上游真相源：`tracks/product/requirement-source.md`、`tracks/product/prd.md`
- 交付物：`tracks/data/schema-baseline.md`

## 任务清单
<!-- HA_AUTO:BEGIN task-slice-ledger:v1 -->
> 尚未 harden：请运行 `python "<path-to-skill>/scripts/harden_package.py" <package> --path "<project-root>"`，把本模块的 `ledger_id/task_node_id/write_scope/upstream_freeze_refs` 注入到任务分片。
<!-- HA_AUTO:END task-slice-ledger:v1 -->

### 建议项（手工，可选）
- [ ] 冻结“既有真相源”范围（表/字段/索引/枚举/状态）
- [ ] 冻结“增量设计”范围（新增/变更与迁移策略）
- [ ] 明确字段责任与录入方式
