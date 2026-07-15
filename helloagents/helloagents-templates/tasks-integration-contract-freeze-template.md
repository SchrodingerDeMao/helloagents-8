
# Integration：契约冻结（{{FEATURE}}）

- ledger：`ledgers/integration/contract-freeze/ledger.csv`
- ledger_id：`integration/contract-freeze`
- depends_on_ledgers：`data/schema-baseline|data/interaction-model`
- write_scope：`[?]`
- 交付物：
  - `tracks/backend/api-spec.md`
  - `tracks/frontend/implementation-and-interaction.md`
  - `tracks/integration/fe-be-contract.md`

## 任务清单
<!-- HA_AUTO:BEGIN task-slice-ledger:v1 -->
> 尚未 harden：请运行 `python \"<path-to-skill>/scripts/harden_package.py\" <package> --path \"<project-root>\"`，把本模块的 `ledger_id/task_node_id/write_scope/upstream_freeze_refs` 注入到任务分片。
<!-- HA_AUTO:END task-slice-ledger:v1 -->

## 技能联动（自动）
<!-- HA_AUTO:BEGIN skill-bindings:SKILL_BINDINGS_INTEGRATION:v1 -->
{{SKILL_BINDINGS_INTEGRATION}}
<!-- HA_AUTO:END skill-bindings:SKILL_BINDINGS_INTEGRATION:v1 -->
