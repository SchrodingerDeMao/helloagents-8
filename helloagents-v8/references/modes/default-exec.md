# 默认执行模式（TASK_MASTER）

## 适用场景

- 先冻结方案包，再按 `outputs/task.md` 推进实现
- 需要按阶段 A/B/C/D 审阅完整执行结构（若 `prototype_intent=NOT_REQUIRED`，按 `references/state.md` 的阶段别名映射理解）
- 还没有进入表格化分派或 CSV 单条执行

## 当前状态主源

- 当前状态主源：`outputs/task.md`
- 结构真相源：`tracks/*`
- CSV 角色：从方案包导出的执行台账快照
- 若当前方案包已明确 `prototype_intent=NOT_REQUIRED`，则本页沿用的完整口径“阶段 C / 阶段 D”应按裁剪视图理解为“阶段 B / 阶段 C”；以 `references/state.md` 为准。

## 推荐顺序

1. `~plan` 生成并冻结方案包
2. `harden_package.py` 生成 `outputs/task.md`
3. 在 `outputs/task.md` 推进任务状态
4. 需要表格化派工时再执行 `~plan2csv`
5. 如需把状态投影到 CSV，再执行 `sync_task_and_csv_status.py --from task --to csv`（仅适用于已生成 `outputs/task.md` 的 v2 方案包）

## 最小命令

> 说明：`{SCRIPT_DIR}` 表示 `helloagents-v8/scripts` 的绝对路径；复制执行前请先替换。

```bash
python -X utf8 "{SCRIPT_DIR}/harden_package.py" <plan-dir> --path <repo>
python -X utf8 "{SCRIPT_DIR}/validate_package.py" --path <repo> <package-name>
python -X utf8 "{SCRIPT_DIR}/export_plan_to_issues_csv.py" <plan-dir> --path <repo>
python -X utf8 "{SCRIPT_DIR}/sync_task_and_csv_status.py" <plan-v2-dir> --path <repo> --csv issues/<file>.csv --from task --to csv --dry-run
```

## 护栏

- 默认模式下不要把 CSV 长期当作隐式第二真相源
- 共享状态源回写只允许主代理串行执行
- `release-gate` 仍是交付放行真相源；只有在准备宣称“已完成交付”时，才额外执行 `validate_package.py --require-finalized`
