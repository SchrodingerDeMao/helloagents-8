# CSV 执行模式（CSV_MASTER）

## 适用场景

- 已经有 `issues/*.csv`，需要按 owner / area / phase 筛选和续做
- 需要单条 issue 协调、memories 生成、commit message 生成
- 需要把 CSV 作为当前执行会话状态主源

## 当前状态主源

- `CSV_MASTER` 的完整语义统一以 `../state.md` 的“统一执行口径（SSOT）”章节为准；本页只保留 CSV 模式视角的最小摘要。
- 当前状态主源：指定 master CSV
- 结构真相源：`tracks/*`
- 人类视图：`outputs/task.md`
- 共享状态同步入口：`sync_task_and_csv_status.py`（仅适用于已生成 `outputs/task.md` 的 v2 方案包）

## 核心脚本

- 选行与执行简报：`../../scripts/csv_exec/execute_issue_from_csv.py` / `.mjs`
- memories 生成：`../../scripts/csv_exec/kb_memory_from_csv.py` / `.mjs`
- commit message 生成：`../../scripts/csv_exec/commit_message_from_csv.py` / `.mjs`
- task / CSV 同步：`../../scripts/sync_task_and_csv_status.py`（legacy `plan/*` 需先迁移到 `plan_v2`）

## 推荐顺序

1. `~plan2csv` 或 `export_plan_to_issues_csv.py` 导出 master CSV
2. `execute_issue_from_csv.*` 选择 issue 并生成执行简报
3. 主代理或执行会话根据该行边界完成实现与验证
4. 写回 CSV 状态
5. 生成 memories
6. 生成 commit message
7. `csv -> task` 同步
8. 如需放行预演，再执行 `csv -> release-gate --dry-run`

## 最小命令

> 说明：`{SCRIPT_DIR}` 表示 `HelloAgents_v8/scripts` 的绝对路径；复制执行前请先替换。

```bash
python -X utf8 "{SCRIPT_DIR}/csv_exec/execute_issue_from_csv.py" --csv issues/<file>.csv --id <HA...> --summary-format markdown
python -X utf8 "{SCRIPT_DIR}/csv_exec/execute_issue_from_csv.py" --csv issues/<file>.csv --id <HA...> --set dev_state=进行中 --append-note blocked_reason=waiting-for-review --write-csv
python -X utf8 "{SCRIPT_DIR}/csv_exec/kb_memory_from_csv.py" --csv issues/<file>.csv --id <HA...> --update-index
python -X utf8 "{SCRIPT_DIR}/csv_exec/commit_message_from_csv.py" --csv issues/<file>.csv --id <HA...> --out .git/commit-msg.txt
python -X utf8 "{SCRIPT_DIR}/sync_task_and_csv_status.py" <plan-v2-dir> --path <repo> --csv issues/<file>.csv --from csv --to task --conflict-policy prefer-csv
python -X utf8 "{SCRIPT_DIR}/sync_task_and_csv_status.py" <plan-v2-dir> --path <repo> --csv issues/<file>.csv --from csv --to release-gate --dry-run
```

## 护栏

- CSV 执行模式不替代 `tracks/*`
- `csv -> release-gate` 当前仅允许 dry-run
- `@csv_row_binding_mode=RELAXED` 当前仍为预留语义；真实同步仅支持 `STRICT`
- 共享状态源写回只允许主代理串行执行
- 不再主推任何旧外置 CSV 技能或外部 prompt 作为主入口
