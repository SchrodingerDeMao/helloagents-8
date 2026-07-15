# Integration：FE-BE 对接（MINIMAL_REQUIRED）（{{FEATURE}}）

- ledger：`ledgers/integration/fe-be/ledger.csv`
- ledger_id：`integration/fe-be`
- depends_on_ledgers：`frontend/static|backend/implementation|integration/contract-freeze`
- write_scope：`[?]`
- 交付物：`outputs/integration/fe-be-handoff.md`

## 任务清单
<!-- HA_AUTO:BEGIN task-slice-ledger:v1 -->
> 尚未 harden：请运行 `python "<path-to-skill>/scripts/harden_package.py" <package> --path "<project-root>"`，把本模块的 `ledger_id/task_node_id/write_scope/upstream_freeze_refs` 注入到任务分片。
<!-- HA_AUTO:END task-slice-ledger:v1 -->

### 建议项（手工，可选）
- [ ] 先补齐 contract_matrix/handoff_checklist 的最小锚点，再推进联调任务
- [ ] evidence_id 统一归档到可回放位置（录屏/日志/请求回放）

## 技能联动（自动）
<!-- HA_AUTO:BEGIN skill-bindings:SKILL_BINDINGS_INTEGRATION:v1 -->
{{SKILL_BINDINGS_INTEGRATION}}
<!-- HA_AUTO:END skill-bindings:SKILL_BINDINGS_INTEGRATION:v1 -->
