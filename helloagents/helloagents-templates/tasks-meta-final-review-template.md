# Meta：总验收审查（{{FEATURE}}）

- ledger：`ledgers/meta/final-review/ledger.csv`
- ledger_id：`meta/final-review`
- write_scope（meta 专用，默认只允许主控会话）：`{{PACKAGE_PREFIX}}/tracks/acceptance/release-gate.md`

## 任务清单
<!-- HA_AUTO:BEGIN task-slice-ledger:v1 -->
> 尚未 harden：请运行 `python "<path-to-skill>/scripts/harden_package.py" <package> --path "<project-root>"`，把本模块的 `ledger_id/task_node_id/write_scope/upstream_freeze_refs` 注入到任务分片。
<!-- HA_AUTO:END task-slice-ledger:v1 -->

### 建议项（手工，可选）
- [ ] 复跑：`python "<path-to-skill>/scripts/validate_package.py" <package> --path "<project-root>" --require-finalized` 通过
- [ ] release gate 放行结论与证据回链
