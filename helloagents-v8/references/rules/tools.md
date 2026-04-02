# 工具调用规则（HelloAgents_v8）

本规则定义：
- 内部阶段模块（evaluate/analyze/design/develop/tweak/kb/templates）的调用门控
- 脚本执行规范（路径、编码、参数、错误恢复）
- 脚本执行报告（ExecutionReport JSON）与 AI 降级接手流程

> 目标：把“重复性、纯文件/结构化动作”交给脚本做；把“理解、决策、内容生成”留给 AI 做。

## 内容一览

- 0. 脚本模式判定（必做）
- 0.1 回执门禁（强制）
- 1. 路径基准（必读）
- 2. 脚本调用规范
- 3. 脚本存在性检查与降级
- 4. ExecutionReport（脚本执行报告机制）
- 5. 常见错误与恢复

---

## 0. 脚本模式判定（必做）

为适配**无脚本环境**并提升一致性与可预测性，调用脚本前必须先判定脚本模式：

- 若用户明确要求“无脚本/不允许运行脚本” → 设置 `SCRIPTS_ENABLED=false`，并按 `noscript.md` 执行手动流程。
- 若 Python 不可用、脚本文件不存在、或脚本运行失败（权限/策略/路径） → **默认停止**并在对话中给出错误与排错建议；只有在用户明确授权“允许无脚本降级/允许手工流程”时，才切换到无脚本模式（`SCRIPTS_ENABLED=false`），并按 `noscript.md` 继续；禁止静默降级导致流程不可预测。
- 仅当 `SCRIPTS_ENABLED=true` 且脚本存在且 Python 可用时，才进入下文的 `2.x` 脚本调用规范。

---

## 0.1 回执门禁（强制）

当走“脚本路径”（`SCRIPTS_ENABLED=true`）时，必须在本轮最终回复中为每个已执行脚本贴出“执行回执”，至少包含：

- 实际执行命令（含绝对路径与参数，Windows 下用双引号包裹）
- stdout（必须包含脚本输出的 JSON：ExecutionReport 或 validate 结果）
- stderr（若有）

若无法提供回执（例如脚本未执行/输出丢失/只口头声称）：必须视为“未执行”，停止后续阶段推进；不得手工补齐并宣称“已按脚本生成/已 validate/harden”。

---

## 1. 路径基准（必读）

```yaml
SKILL_ROOT: helloagents-v8/           # 本技能目录（SKILL.md 所在目录）
SCRIPT_DIR: {SKILL_ROOT}/scripts/     # 脚本目录
TEMPLATE_DIR: {SKILL_ROOT}/helloagents-v8-templates/ # 模板目录（供脚本 create/validate/migrate 读取）
WORKSPACE_DIR: <项目根目录>/helloagents/
```

说明：
- **脚本模板目录**：本技能采用 `helloagents-v8-templates/` 作为脚本模板根目录（非 `assets/templates/`）。
- **工作区目录**：所有方案包/知识库文件一律落在用户项目的 `helloagents/` 下。

---

## 2. 脚本调用规范

### 2.1 基本要求

1. 始终使用绝对路径调用脚本，并用双引号包裹路径（Windows 兼容）
2. 强制开启 UTF-8：`python -X utf8`
3. 项目根目录 `--path` 为可选参数；不传时脚本默认使用当前工作目录（cwd）

### 2.2 脚本清单与用法

```yaml
create_package.py:
  用法: python -X utf8 "{SCRIPT_DIR}/create_package.py" <feature> [--type <implementation|overview>] [--path <项目根目录>]
        [--complexity-initial <TWEAK|LIGHT|STANDARD|UNKNOWN>] [--complexity-review <TWEAK|LIGHT|STANDARD|UNKNOWN>]
        [--delivery-mode <NORMAL|CLOSE_LOOP>] [--plan-version <v1|v2>]
        [--prototype-intent <REQUIRED|NOT_REQUIRED|UNKNOWN>] [原型参数...]
  产物: 默认为 helloagents/plan_v2/YYYYMMDDHHMM_<feature>/{manifest.md,tracks/**,outputs/**}；传 `--plan-version v1` 时兼容 `helloagents/plan/.../{why.md,how.md,task.md}`
  说明: v2 implementation 允许先以 `--prototype-intent UNKNOWN` 创建 draft 方案包；若为 `REQUIRED`，还需继续补齐原型交付类型、框架同步、源码工程目录与交付物导出目录；若要进入 finalized / develop，必须把原型判定收口为 `REQUIRED` 或 `NOT_REQUIRED`

harden_package.py:
  用法: python -X utf8 \"{SCRIPT_DIR}/harden_package.py\" <package-name-or-path> [--path <项目根目录>]
  产物: JSON（ExecutionReport；v2 会根据 tracks 幂等生成/覆盖 outputs/why.md、outputs/how.md、outputs/task.md）
  说明: 在 ~plan 之后用于“骨架补齐 + Gate 注入”，严格反幻觉：不写死未在真相源出现的事实性结论；`outputs/task.md` 会把 `release-gate` / `test-cases` 展开为 `3.1.2.x` / `3.1.3.x.x` 多级编号任务，最细测试用例自动附加标准执行正文；状态同步升级后，最小任务节点会额外写入稳定 `task_node_id`

validate_package.py:
  用法: python -X utf8 "{SCRIPT_DIR}/validate_package.py" [--path <项目根目录>] [--require-finalized] [--issues-csv <issues/*.csv>] [<package-name>]
  产物: JSON（单包或全量校验结果；保留 legacy `final_gate.score/passed`，并新增 `score_contract_version / stage_route / stage_scores / stage_gate` 用于阶段成熟度展示）
  说明: 若传入 `--issues-csv`，会额外校验 `task_node_id`、CSV 绑定模式与状态同步字段是否齐全；旧包未启用状态同步时默认不阻断

export_plan_to_issues_csv.py:
  用法: python -X utf8 "{SCRIPT_DIR}/export_plan_to_issues_csv.py" [<plan-or-task-path>] [--path <项目根目录>]
        [--out <issues/*.csv>] [--priority <P1>] [--prefix <HA...>] [--split-checkbox] [--dry-run]
        [--tool-script <helloagents_plan_to_issues_csv.mjs>]
  产物: issues/*.csv（UTF-8 BOM）
  说明: v8 内嵌入口，默认调用 {SCRIPT_DIR}/helloagents_plan_to_issues_csv.mjs；默认导出最新方案包。`--tool-script` 仅保留给 HelloAgents_v8 包内维护脚本覆盖，不接受外部技能/外部 prompt 路径。若 `manifest.md` 启用接口模式且 `tracks/integration/fe-be-contract.md` 存在有效接口级四链路矩阵，则导出 `interface_matrix`；否则回退 `task_headings`。导出结果会额外带出 `task_node_id`、`task_status_snapshot`、同步模式快照与批次字段

sync_task_and_csv_status.py:
  用法: python -X utf8 "{SCRIPT_DIR}/sync_task_and_csv_status.py" [<plan-v2-dir>] [--path <项目根目录>]
        --csv <issues/*.csv> --from <task|csv> --to <csv|task|release-gate>
        [--dry-run] [--conflict-policy <report-and-stop|prefer-task|prefer-csv>]
        [--issue-id <HA...>]... [--task-node-id <tn-...>]...
  产物: JSON（`changes` / `conflicts` / `warnings` 摘要；非 dry-run 时回写目标文件）
  说明: 只做显式受控同步；支持 `task -> csv`、`csv -> task`，以及 `csv -> release-gate --dry-run` 预演。输入契约要求目标方案包为 v2，且必须存在 `outputs/task.md`；legacy `helloagents/plan/*` 不属于该脚本的直接同步输入。真实共享状态源回写只允许主代理串行执行

run_regression_chain.py:
  用法: python -X utf8 "{SCRIPT_DIR}/run_regression_chain.py" [--workspace-dir <empty-dir>] [--feature <name>]
        [--skip-writeback] [--skip-validate] [--cleanup]
  产物: 临时/指定工作区下的回归方案包、issues CSV 与 JSON 摘要
  说明: 仅供 `HelloAgents_v8` 维护/发版前回归，不属于日常主路径命令；会串行验证
        `create_package -> harden_package -> export_plan_to_issues_csv -> sync_task_and_csv_status -> validate_package`，
        并默认补做 `csv -> task`、`task -> csv` 的真实写回校验

update_package_metadata.py:
  用法: python -X utf8 "{SCRIPT_DIR}/update_package_metadata.py" <package-name|package-path> [--path <项目根目录>]
        [--pkg-type <implementation|overview>] [--complexity-initial <...>] [--complexity-review <...>] [--delivery-mode <...>]
        [--final-confirm <YES|NO>] [--apply-to <why|how|task|all>] [--dry-run]
  产物: 更新 v1 `why/how/task` 或 v2 `outputs/why|how|task` 的元信息；v2 会同步 `manifest.md`（默认仅 why / outputs/why.md）

list_packages.py:
  用法: python -X utf8 "{SCRIPT_DIR}/list_packages.py" [--path <项目根目录>] [--history] [--format <table|json>]

migrate_package.py:
  用法: python -X utf8 "{SCRIPT_DIR}/migrate_package.py" <package-name> [--path <项目根目录>] [--status <completed|skipped>] [--plan-version <auto|v1|v2>] [--all] [--dry-run] [--backup|--no-backup] [--yes]
  产物: `plan/` 或 `plan_v2/` 方案包迁移到 `history/YYYY-MM/` + 更新 `history/index.md`

project_stats.py:
  用法: python -X utf8 "{SCRIPT_DIR}/project_stats.py" [--path <项目根目录>]
  产物: JSON（规模、技术栈、依赖、目录深度、阈值判定）

upgradewiki.py:
  用法: python -X utf8 "{SCRIPT_DIR}/upgradewiki.py" --scan|--init|--backup|--write <json-file> [--path <项目根目录>]
  说明: 仅做文件系统操作；内容分析由 AI 在 kb 阶段完成
```

---

## 3. 脚本存在性检查与降级

调用任何脚本前，必须验证脚本文件存在：
- 存在：正常执行
- 不存在：**默认停止**并提示用户处理（或给出替代命令/路径修正）；只有在用户明确授权“允许无脚本降级/允许手工流程”时，才切换到无脚本模式（`SCRIPTS_ENABLED=false`），并按 `noscript.md` 的手动流程执行（创建目录/写入文件/移动目录/更新索引等）

---

## 4. ExecutionReport（脚本执行报告机制）

部分脚本会输出 JSON 格式的执行报告，用于 AI 在脚本失败或部分完成时继续接手。

### 4.1 报告结构

```json
{
  "script": "create_package",
  "success": true,
  "completed": [
    { "step": "创建 plan_v2/ 目录", "result": "helloagents/plan_v2/202501_login", "verify": "检查目录是否存在" }
  ],
  "failed_at": "写入 manifest.md",
  "error_message": "权限不足...",
  "pending": ["写入 manifest.md", "写入 tracks/*", "写入 outputs/*"],
  "context": {
    "feature": "user-login",
    "pkg_type": "implementation",
    "plan_version": "v2",
    "package_path": "..."
  }
}
```

### 4.2 AI 降级接手流程（必须执行质量检查）

1. 解析脚本输出的 JSON
2. `success=true`：继续后续阶段流程
3. `success=false`：
   - 逐条核验 `completed`（目录/文件确实存在、内容不为空）
   - 若发现 completed 不可信/不完整：先修复
   - 按 `pending` 列表补齐剩余动作

> 注意：降级接手时仍需遵守输出 SSOT（`../../helloagents-v8-templates/output-format.md`）与“强确认门禁”。

---

## 5. 常见错误与恢复

```yaml
Python 不可用:
  - 尝试 python3
  - 仍失败 → 默认停止并提示排错；仅当用户明确授权“允许无脚本降级/允许手工流程”时，才切换到无脚本模式（SCRIPTS_ENABLED=false），按 `noscript.md` 执行

路径错误:
  - 目录不存在 → 创建后重试
  - 权限不足 → 停止并提示用户处理

模板缺失:
  - create_package 依赖 helloagents-v8-templates/
  - create_package 模板缺失 → 先提示并中止脚本路径，改走 AI 直接生成文件内容
  - validate_package 若缺模板 → 仅允许章节提示校验降级为 warning；结构/门禁校验继续执行
```
