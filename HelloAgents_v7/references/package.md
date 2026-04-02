# 方案包生命周期（HelloAgents_v7）

## 内容一览

- 路径规范（v1/v2 并行）
- v1 结构（兼容）
- v2 结构（当前默认）
- outputs 生成策略（冻结）
- plan2csv 入口与安全口径（冻结）
- migrate 安全门禁（强制）
- 元数据与状态符号
- 生命周期
- 回归证据（C1 落地回执）
- 影响面映射证据（S2）

## 路径规范（v1/v2 并行）

- v1 工作区：`helloagents/plan/YYYYMMDDHHMM_<feature>/`
- v2 工作区：`helloagents/plan_v2/YYYYMMDDHHMM_<feature>/`
- 历史区：
  - v1：`helloagents/history/YYYY-MM/YYYYMMDDHHMM_<feature>/`
  - v2：`helloagents/history/YYYY-MM/v2_YYYYMMDDHHMM_<feature>/`

## v1 结构（兼容）

- 必需文件：`why.md`、`how.md`、`task.md`
- `task.md` 必须包含：
  - `DAG（依赖关系图）`
  - `快速落地路径（推荐执行顺序）`

## v2 结构（当前默认）

- 目录：`manifest.md + tracks/* + outputs/*`
- 最小字段（manifest）：
  - `@plan_version: v2`
  - `@pkg_type`
  - `@complexity_initial`
  - `@complexity_review`
  - `@delivery_mode`
  - `@final_confirm`
  - `@created_at`
  - `@generated_by`
- 必需 tracks（冻结文件名）：
  - `tracks/ssot/contract.md`
  - `tracks/product/prd.md`
  - `tracks/ux/pages.md`
  - `tracks/ux/states.md`
  - `tracks/ui/design-tokens.md`
  - `tracks/backend/api-impact.md`
  - `tracks/frontend/page-plan.md`
  - `tracks/test/test-plan.md`
  - `tracks/review/risk-gate.md`
- 必需 outputs：
  - `outputs/why.md`
  - `outputs/how.md`
  - `outputs/task.md`（唯一任务源）

## outputs 生成策略（冻结）

- `tracks/*` 是真相源，`outputs/*` 是生成视图。
- 禁止手工编辑 `outputs/*`；需要修改口径时，先改 `tracks/*` 再执行 `scripts/harden_package.py`。
- `harden` 必须可重复执行且保持幂等；输出摘要写入 `outputs_sha256.json`。

## plan2csv 入口与安全口径（冻结）

- 对外唯一入口：`HelloAgents_v7/scripts/export_plan_to_issues_csv.py`
- 解析引擎：`HelloAgents_v7/scripts/helloagents_plan_to_issues_csv.mjs`（不作为独立入口）
- 默认模式：不启用 `--split-checkbox`
- 必须支持：`--dry-run`
- CSV 注入防护：
  - 命中规则：去前导空白/Tab 后若以 `=`、`+`、`-`、`@` 开头
  - 默认 `escape`：前置单引号 `'`
  - 严格 `reject`：直接失败并退出码 `1`
  - 回执字段：`sanitized_cells`、`rejected_cells`
- 导出后必须落盘 `issues_stats.txt`，记录 `###` 数量与 issues 行数一致性。

## migrate 安全门禁（强制）

- 强制支持并执行：`--dry-run`、`--backup`、`--yes`
- 未带 `--yes` 禁止写操作
- 路径安全：规范化后限制仓库内；拒绝 `..`；拒绝 symlink/junction 越界
- 一致性保障：
  - 单实例互斥（锁文件）
  - 两阶段迁移（prepare/apply）
  - phase journal + fencing token
  - 支持 `--resume` / `--rollback`
- 前置门禁：git 仓库内要求工作区干净；非 git 路径会给出“跳过 git 门禁”提示。

## 元数据与状态符号

- 元数据（v1/v2 通用口径）：
  - `@pkg_type: implementation|overview`
  - `@status: completed|skipped | YYYY-MM-DD HH:mm`
  - `@final_confirm: YES|NO（...）`
- 状态符号：
  - `[ ]` 待执行
  - `[√]` 已完成
  - `[X]` 执行失败
  - `[-]` 跳过
  - `[?]` 待确认

## 生命周期

1. 设计阶段创建方案包（v1/v2）。
2. 实施阶段按 `task.md`（v1）或 `outputs/task.md`（v2）执行并更新状态。
3. 完成后迁移到 `history/` 并更新索引。

## 回归证据（C1 落地回执）

- 证据目录：`helloagents/evidence/202603031924_c1-planv2-evidence/run_20260303192419/`
- 关键文件：
  - `outputs_sha256.json`
  - `08_perf.json`
  - `09_rollback.report.txt`
  - `10_migrate.dry_run.txt`
  - `11_backup_tree.txt`
  - `12_migrate.fault_injection.report.txt`
  - `backup/`
- 关键结果摘要：
  - 闭环：`create(v2) -> harden -> validate -> plan2csv(dry-run/落盘) -> migrate(dry-run/--yes --backup) -> list` 已跑通
  - `plan2csv`：`splitCheckbox=false`，`sanitized_cells=0`，`rejected_cells=0`
  - 性能门禁：10/50/200 样本在同机 `cold/warm` 门禁均通过（详见 `08_perf.json`）
  - v1 兼容：`08_perf.json.v1_compat` 显示 `validate_ok=true` 且 `plan2csv_dry_run_ok=true`
  - 回滚：`09_rollback.report.txt` 与 `12_migrate.fault_injection.report.txt` 已验证 `rollback/resume`

## 影响面映射证据（S2）

| 影响类别 | 任务ID | 证据文件 |
| --- | --- | --- |
| 脚本链路 | `2.1/3.1/4.1/5.1/5.2/6.1/6.2` | `01_create.report.json`、`02_harden.report.json`、`03_validate.report.json`、`05_plan2csv.report.json`、`07_migrate.report.json` |
| 模板 | `1.1` | `03_validate.report.json`、`tree.txt`（run 产物） |
| 文档规范 | `0.1/0.2/7.1` | `06_list.report.json`、`09_rollback.report.txt` |
| 发布门禁回归 | `8.1/8.2` | `08_perf.json`、`10_migrate.dry_run.txt`、`11_backup_tree.txt`、`12_migrate.fault_injection.report.txt` |

无脚本环境下的手动流程见：`references/rules/noscript.md`。
