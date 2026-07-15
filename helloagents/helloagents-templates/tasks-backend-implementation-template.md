# Backend：实现（{{FEATURE}}）

- ledger：`ledgers/backend/implementation/ledger.csv`
- ledger_id：`backend/implementation`
- depends_on_ledgers：`data/schema-baseline|data/interaction-model|integration/contract-freeze`
- write_scope：`[?]`
- 上游冻结口径：`tracks/backend/api-spec.md`、`tracks/frontend/implementation-and-interaction.md`、`tracks/integration/fe-be-contract.md`
- 交付物：以真实工程代码变更 + `evidence_id` 回链为准（本模块不再冻结契约文档）

## 任务清单
<!-- HA_AUTO:BEGIN task-slice-ledger:v1 -->
> 尚未 harden：请运行 `python "<path-to-skill>/scripts/harden_package.py" <package> --path "<project-root>"`，把本模块的 `ledger_id/task_node_id/write_scope/upstream_freeze_refs` 注入到任务分片。
<!-- HA_AUTO:END task-slice-ledger:v1 -->

### 建议项（手工，可选）
- [ ] 冻结接口清单与字段契约
- [ ] 关联实体字段口径：提交字段（通常 *Id）+ 展示字段（通常 *Name/label/code/status）一并冻结并在响应返回（禁止只返外键 id）
- [ ] 避免前端拼口径：同页需组合多域数据时优先后端聚合返回展示 VO，避免前端 N+1/循环补接口
- [ ] 实现事务/幂等/补偿与状态迁移

## 技能联动（自动）
<!-- HA_AUTO:BEGIN skill-bindings:SKILL_BINDINGS_BACKEND:v1 -->
{{SKILL_BINDINGS_BACKEND}}
<!-- HA_AUTO:END skill-bindings:SKILL_BINDINGS_BACKEND:v1 -->

