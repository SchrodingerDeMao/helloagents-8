# 状态管理（HelloAgents_v8）

## 状态变量

- `WORKFLOW_MODE`: `INTERACTIVE | AUTO_FULL | AUTO_PLAN`
- `CURRENT_STAGE`: `EVALUATE | TWEAK | ANALYZE | DESIGN | DEVELOP | KB`
- `SCRIPTS_ENABLED`: `true/false`（默认 `true`；仅当用户明确要求无脚本，或脚本路径失败后用户明确授权“允许无脚本降级/允许手工流程”时，才置为 `false`）
- `MODE_EXECUTION`: `true/false`
- `EXECUTION_MODE`: `DEFAULT | CSV | LEDGER`（默认 `DEFAULT`）
- `AUTO_EXPORT_ISSUES_CSV`: `true/false`（默认 `true`；在 `~plan` 结束后自动执行 `plan -> issues CSV` 导出）
- `HA_MULTI_AGENT`: `auto/off`（默认 `auto`）
- `HA_EXPLORER_SLICES`: `auto/off/2/4`（默认 `auto`）
- `DELIVERY_MODE`: `NORMAL | CLOSE_LOOP`（默认 `NORMAL`；`CLOSE_LOOP` 额外强制：知识库 + 记忆体 + 提交准备；若由 `~ship` 进入则视为用户已表达“本地提交”意图，但真正执行 commit 前仍必须再次确认）
- `KB_CREATE_MODE`: `0 | 1 | 2 | 3`（默认 `1`）
- `CREATED_PACKAGE`: 当前设计阶段创建的方案包路径
- `CURRENT_PACKAGE`: 当前执行阶段选中的方案包路径
- `CURRENT_MASTER_CSV`: 当前 `CSV_MASTER` 模式绑定的 master CSV 路径
- `KB_SKIPPED`: 是否跳过知识库操作

## 用户覆写（提示词开关）

- `HA_MULTI_AGENT=off`：强制禁用多代理
- `HA_EXPLORER_SLICES=off|2|4`：控制 explorer 分片并行
- `AUTO_EXPORT_ISSUES_CSV=false`：关闭 `~plan` 阶段结束后的自动 CSV 导出

## 命令触发状态设置

- `~auto`：`WORKFLOW_MODE=AUTO_FULL`，`CURRENT_STAGE=EVALUATE`
- `~ship`：`WORKFLOW_MODE=AUTO_FULL`，`CURRENT_STAGE=EVALUATE`，`DELIVERY_MODE=CLOSE_LOOP`（包含闭环交付与本地提交准备；真正执行 commit 前仍需确认）
- `~plan`：`WORKFLOW_MODE=AUTO_PLAN`，`CURRENT_STAGE=EVALUATE`
- `~plan2csv`：保持当前阶段不变，触发一次方案包导出（默认最新包）
- `~exec`：`MODE_EXECUTION=true`，`EXECUTION_MODE=DEFAULT`，`CURRENT_STAGE=DEVELOP`
- `~exec --mode csv`：`MODE_EXECUTION=true`，`EXECUTION_MODE=CSV`，`CURRENT_STAGE=DEVELOP`
- `~exec --mode ledger`：预留入口，`EXECUTION_MODE=LEDGER`；其完整语义以下方“统一执行口径（SSOT）”章节为准。
- `~init/~upgrade`：`CURRENT_STAGE=KB`

## 阶段流转

- `EVALUATE` 判定 `TWEAK` → `TWEAK`
- `EVALUATE` 判定 `LIGHT/STANDARD` → `ANALYZE`
- `ANALYZE` 完成 → `DESIGN`
- `DESIGN` 确认后 → `DEVELOP`
- `DEVELOP` 完成 → 结束并清理状态

## 统一执行口径（SSOT）

> 以下 4 组规则以本节为唯一真相源：`prototype_intent=NOT_REQUIRED` 的阶段别名、`@status_sync_mode` 枚举、`@status_sync_backwrite_release_gate` 的当前语义、`ledger` 预留模式。其他文档只保留与当前上下文直接相关的最小摘要，不再重复完整口径。

### 1. 阶段别名（无原型场景）

- 默认完整口径使用四阶段命名：阶段 A / 阶段 B / 阶段 C / 阶段 D。
- 当 `prototype_intent=NOT_REQUIRED` 时，任务视图裁剪为 `A → B → C`。
- 此时完整口径中的“阶段 C / 阶段 D”，分别对应裁剪视图中的“阶段 B / 阶段 C”。
- 因此在阅读 `develop`、`package`、`final-skill-guide`、`multi_agent` 等沿用完整四阶段命名的正文时，若当前方案包已明确 `prototype_intent=NOT_REQUIRED`，必须按上述映射理解，不得把“无原型阶段 C”误读成“正式并行开发”。

### 2. 状态主源模式

- 合法枚举为：`OFF | TASK_MASTER | CSV_MASTER | LEDGER_MASTER`。
- `OFF`：显式关闭状态同步，仅保留快照导出；若 `@status_sync_enabled=TRUE`，则不得与该模式同时使用。
- `TASK_MASTER`：默认主模式；`outputs/task.md` 是当前状态主源。
- `CSV_MASTER`：显式进入 `~exec --mode csv` 或使用 `../scripts/csv_exec/execute_issue_from_csv.py` / `../scripts/csv_exec/execute_issue_from_csv.mjs` 时启用；指定 master CSV 是当前执行会话状态主源。
- `LEDGER_MASTER`：仅预留；当前只定义术语，不提供真实回写实现，也不应被理解为可执行模式。
- 当前真正可执行的状态主源模式只有 `TASK_MASTER` 与 `CSV_MASTER`；`OFF` 用于显式关闭同步，`LEDGER_MASTER` 仅保留未来扩展语义。
- `tracks/*` 仍然是结构真相源；`outputs/task.md`、CSV、ledger 都是执行视图或执行台账。
- `phase` 仅用于 `issues/*.csv` 的分派/筛选维度（例如 `owner / area / phase`），不等于 `CURRENT_STAGE`；流程阶段枚举仍只以 `CURRENT_STAGE` 为准。

### 3. `release-gate` 回写字段与同步约定

- `AUTO_EXPORT_ISSUES_CSV=true` 只表示自动导出 CSV 快照；不表示自动启用双向状态覆盖。
- 新包默认写入：`@status_sync_mode=TASK_MASTER`、`@status_sync_enabled=FALSE`、`@status_sync_conflict_policy=report-and-stop`、`@status_sync_backwrite_release_gate=FALSE`。
- `@status_sync_backwrite_release_gate` 当前是预留/声明字段：即使设为 `TRUE`，现阶段也不会开启真实 `release-gate` 写回；真实能力仍以脚本实现为准。
- `task -> csv`、`csv -> task`、`csv -> release-gate` 都必须通过 `../scripts/sync_task_and_csv_status.py` 显式触发。
- `sync_task_and_csv_status.py` 当前输入契约依赖 v2 方案包的 `outputs/task.md`；legacy `helloagents/plan/*` 仅保留读取/迁移兼容，不属于该脚本的直接同步输入。
- `@csv_row_binding_mode=STRICT` 是当前唯一已落地的同步绑定模式；`RELAXED` 仍为预留声明，现阶段不得把它当作已实现能力。
- `csv -> release-gate` 当前仅支持 `--dry-run`；缺 `evidence_id` 或 `release_gate_refs` 时必须阻断。
- 共享状态源（`outputs/task.md` / master CSV / `tracks/acceptance/release-gate.md`）只允许主代理串行回写；子代理只能消费快照或 worklist。

### 4. `ledger` 预留模式

- `~exec --mode ledger` 目前只是预留入口；当前仅占位，不进入真实执行/真实回写。
- `LEDGER_MASTER` 当前仅保留术语与未来扩展语义，不纳入现阶段真实回写链路。
- 若文档或提示词提到 `ledger`，默认应解释为“预留，不可执行”，除非未来脚本实现已明确扩展这一能力。

## CSV 最低字段集

- 稳定绑定字段：`id`、`task_node_id`、`traceId`、`interface_id`
- 放行相关字段：`evidence_id`、`release_gate_refs`
- 状态字段：`dev_state`、`review_initial_state`、`review_regression_state`、`git_state`、`task_status_snapshot`
- 备注字段：`notes`

## notes token 约定

- 推荐标准 token：`task_status=...`、`blocked_reason=...`、`skipped_reason=...`
- 允许记录受限验收：`validation_limited:...`、`manual_test:...`、`evidence:...`、`risk:low|medium|high ...`
- 允许记录执行协调/同步痕迹：`owner=...`、`last_sync_direction=...`；但不要把它们当成业务状态字段
- 同步脚本维护的 `sync_batch_id`、`source_mode`、`status_sync_*_snapshot` 使用独立 CSV 列，不写入 `notes`
- 不允许写入敏感信息（账号/密码/token）

## 状态重置协议

以下场景应清理临时状态：
- 流程完成
- 用户取消
- 严重错误终止

清理项：
- `CURRENT_STAGE`
- `MODE_EXECUTION`
- `EXECUTION_MODE`
- `CREATED_PACKAGE`
- `CURRENT_PACKAGE`
- `CURRENT_MASTER_CSV`
- `SCRIPTS_ENABLED`
- `DELIVERY_MODE`
