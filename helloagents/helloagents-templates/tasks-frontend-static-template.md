# Frontend：静态页面（{{FEATURE}}）

- ledger：`ledgers/frontend/static/ledger.csv`
- ledger_id：`frontend/static`
- depends_on_ledgers：`data/schema-baseline|data/interaction-model|integration/contract-freeze`
- write_scope：`[?]`
- 上游冻结口径：`tracks/frontend/implementation-and-interaction.md`、`tracks/backend/api-spec.md`、`tracks/integration/fe-be-contract.md`
- 交付物：以真实工程代码变更 + `evidence_id` 回链为准（本模块不再冻结契约文档）

## 任务清单
<!-- HA_AUTO:BEGIN task-slice-ledger:v1 -->
> 尚未 harden：请运行 `python "<path-to-skill>/scripts/harden_package.py" <package> --path "<project-root>"`，把本模块的 `ledger_id/task_node_id/write_scope/upstream_freeze_refs` 注入到任务分片。
<!-- HA_AUTO:END task-slice-ledger:v1 -->

### 建议项（手工，可选）
- [ ] 在真实前端工程实现静态页面/路由/布局
- [ ] 不接真实接口（接口接入属于 `integration/fe-be`）

## 技能联动（自动）
<!-- HA_AUTO:BEGIN skill-bindings:SKILL_BINDINGS_FRONTEND:v1 -->
{{SKILL_BINDINGS_FRONTEND}}
<!-- HA_AUTO:END skill-bindings:SKILL_BINDINGS_FRONTEND:v1 -->

