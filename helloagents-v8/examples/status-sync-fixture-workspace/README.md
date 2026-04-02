# status-sync-fixture-workspace

这是 `HelloAgents_v8` task / CSV 状态同步升级的最小回归样例工作区。

## 目录说明

- `helloagents/plan_v2/202603161108_demo-status-sync`：v2 样例包，用于验证 `task_node_id`、CSV 导出、双向同步与冲突策略。
- `helloagents/plan/202603161114_legacy-sync-compat`：v1 兼容样例，用于验证 legacy 包的读取/迁移兼容叙事；它不是 `sync_task_and_csv_status.py` 的直接输入。
- `issues/demo-status-sync.csv`：标题级导出样例（由 legacy `helloagents/plan/202603161114_legacy-sync-compat/task.md` 导出，仅用于对比标题级导出结构，不作为状态同步输入）。

> 注意：`sync_task_and_csv_status.py` 当前只接受 v2 方案包（要求存在 `outputs/task.md`）。若要对 legacy `helloagents/plan/*` 做共享状态同步，请先迁移到 `plan_v2`。
- `issues/demo-status-sync-interface.csv`：接口级导出样例（由 v2 样例包导出，可直接配合同步脚本演练）。

## 推荐验证顺序

```bash
python -X utf8 "{SCRIPT_DIR}/harden_package.py" helloagents/plan_v2/202603161108_demo-status-sync --path <workspace>
python -X utf8 "{SCRIPT_DIR}/export_plan_to_issues_csv.py" helloagents/plan/202603161114_legacy-sync-compat/task.md --path <workspace> --out issues/demo-status-sync.csv
python -X utf8 "{SCRIPT_DIR}/export_plan_to_issues_csv.py" helloagents/plan_v2/202603161108_demo-status-sync --path <workspace> --out issues/demo-status-sync-interface.csv
python -X utf8 "{SCRIPT_DIR}/sync_task_and_csv_status.py" helloagents/plan_v2/202603161108_demo-status-sync --path <workspace> --csv issues/demo-status-sync-interface.csv --from task --to csv --dry-run
python -X utf8 "{SCRIPT_DIR}/sync_task_and_csv_status.py" helloagents/plan_v2/202603161108_demo-status-sync --path <workspace> --csv issues/demo-status-sync-interface.csv --from csv --to task --dry-run
python -X utf8 "{SCRIPT_DIR}/validate_package.py" --path <workspace> --issues-csv issues/demo-status-sync-interface.csv 202603161108_demo-status-sync
```

## 样例状态说明

- 当前 v2 样例保留了一组故意制造的冲突，用于验证 `report-and-stop` 与偏好策略。
- 若只想看“干净链路”，请先按需要手动恢复 task / CSV 状态，再执行真实写回验证。
- `csv -> release-gate` 在该样例中只建议做 `--dry-run`；若缺 `evidence_id` 或 `release_gate_refs`，脚本会显式报冲突。
