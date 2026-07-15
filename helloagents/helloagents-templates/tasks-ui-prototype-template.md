# UI：独立原型（{{FEATURE}}）

- ledger：`ledgers/ui/prototype/ledger.csv`
- ledger_id：`ui/prototype`
- depends_on_ledgers：`data/schema-baseline|data/interaction-model`
- write_scope：`[?]`
- 交付物：`tracks/ui/prototype-spec.md`、`tracks/ui/prototype-delivery.md`

## 任务清单
<!-- HA_AUTO:BEGIN task-slice-ledger:v1 -->
> 尚未 harden：请运行 `python "<path-to-skill>/scripts/harden_package.py" <package> --path "<project-root>"`，把本模块的 `ledger_id/task_node_id/write_scope/upstream_freeze_refs` 注入到任务分片。
<!-- HA_AUTO:END task-slice-ledger:v1 -->

### 建议项（手工，可选）
- [ ] 原型页面结构与状态（不得新增 SSOT 未定义字段/状态）
- [ ] 原型交付物与导出路径
- [ ] 原型验收走查（关键路径 + 证据回链 evidence_id；release-gate 由主控会话回填）

## 技能联动（自动）
<!-- HA_AUTO:BEGIN skill-bindings:SKILL_BINDINGS_UI:v1 -->
{{SKILL_BINDINGS_UI}}
<!-- HA_AUTO:END skill-bindings:SKILL_BINDINGS_UI:v1 -->

