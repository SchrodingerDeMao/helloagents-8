# Test：联调验收（{{FEATURE}}）

- ledger：`ledgers/test/integration-acceptance/ledger.csv`
- ledger_id：`test/integration-acceptance`
- depends_on_ledgers：`integration/fe-be`
- write_scope：`[?]`

## 任务清单
<!-- HA_AUTO:BEGIN task-slice-ledger:v1 -->
> 尚未 harden：请运行 `python "<path-to-skill>/scripts/harden_package.py" <package> --path "<project-root>"`，把本模块的 `ledger_id/task_node_id/write_scope/upstream_freeze_refs` 注入到任务分片。
<!-- HA_AUTO:END task-slice-ledger:v1 -->

### 建议项（手工，可选）
- [ ] 按 handoff 文档联调与 UAT
- [ ] 证据回链与 release gate 放行结论

## 技能联动（自动）
<!-- HA_AUTO:BEGIN skill-bindings:SKILL_BINDINGS_TEST_INTEGRATION:v1 -->
{{SKILL_BINDINGS_TEST_INTEGRATION}}
<!-- HA_AUTO:END skill-bindings:SKILL_BINDINGS_TEST_INTEGRATION:v1 -->

