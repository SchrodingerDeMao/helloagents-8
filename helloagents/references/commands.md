# 命令路由（HelloAgents v9）

> 目的：把“中文意图 → 脚本入口 → 最小可执行命令”固定下来，方便新会话快速开工。  
> 说明：脚本真实参数以 `python "<path-to-skill>/scripts/<script>.py" --help` 为准。

## 路径约定

- `<path-to-skill>`：本技能目录（例如：`.../skills/helloagents`；以你机器的实际路径为准）
- `<project-root>`：目标项目根目录（方案包会写到 `<project-root>/helloagents/plan/...`）
- `<package>`：方案包目录名（形如 `YYYYMMDDHHMM_<feature>`）或方案包路径

## 常用入口（按频率排序）

| 你想做什么 | 最小命令 | 说明 |
|---|---|---|
| 创建方案包（默认 Phase A：SSOT 基础文件 + data 台账；不生成实现/对接/测试模块） | `python "<path-to-skill>/scripts/create_package.py" <feature> --path "<project-root>"` | 默认 `delivery-intent=FULLSTACK`、`prototype-mode=FRONTEND_AS_PROTOTYPE`；二期：支持 `--integration-profile/--plan-topology/--package-size-mode`，FULLSTACK 默认 `MINIMAL_REQUIRED + FLAT + DEFAULT` |
| 校验方案包结构/依赖 | `python "<path-to-skill>/scripts/validate_package.py" <package> --path "<project-root>"` | 允许 warnings；强门禁见下方 |
| （可选）生成 data SSOT 草稿（辅助起步；仍需你确认） | `python "<path-to-skill>/scripts/draft_ssot.py" <package> --path "<project-root>"` | 默认 dry-run；`--apply --yes` 才写入 `tracks/data/schema-baseline.md`、`tracks/data/interaction-model.md` 的 `HA_AUTO_DRAFT` 区块；可选：`--ask` 交互追问表级动作（可叠加 `--ask-default-recommended` 回车采用推荐值）；`--strict` 严格检查 schema-migration；`--recommend prompt|heuristic` 为本地提示词规则推理；不会自动标 DONE |
| 刷新总览与分片视图 | `python "<path-to-skill>/scripts/harden_package.py" <package> --path "<project-root>"` | 会刷新 `outputs/task.md`、`outputs/plan-tree.html`、`ledgers/index.md`、`outputs/tasks/**` 自动区块 |
| 继续方案包（新会话入口，给出可选项） | `python "<path-to-skill>/scripts/continue_package.py" <package> --path "<project-root>"` | `--select ... --apply` 触发推进；二期：支持 `--expand-tree <module|all>`（仅 `@plan_topology=TREE`；默认 dry-run；`--apply --yes` 才写入 ledger） |
| 推进阶段（A→E/F/G/H） | `python "<path-to-skill>/scripts/advance_phase.py" <package> --path "<project-root>" --to E --score 9 --enable frontend/static,backend/implementation` | E+ 需要 `@requirement_score>=9` |
| 越界检查（提交前） | `python "<path-to-skill>/scripts/check_write_scope_diff.py" <package> --path "<project-root>" --ledger backend/implementation` | 依赖 git；`write_scope` 需非占位符 |
| 枚举方案包与进度摘要 | `python "<path-to-skill>/scripts/list_packages.py" --path "<project-root>"` | 常用：`--history`（含归档）、`--format json`、`--limit 50` |
| 校验技能联动配置 | `python "<path-to-skill>/scripts/check_bindings.py" --all-modes` | 修改 `references/skill-bindings.toml` 后必跑 |
| 初始化/扫描知识库（可选） | `python "<path-to-skill>/scripts/upgradewiki.py" --init/--scan --path "<project-root>"` | 另见：`--backup`、`--write <plan.json>`（详见 `references/kb.md`） |
| 跑一键脚本回归（维护用） | `python "<path-to-skill>/scripts/run_regression_chain.py" --cleanup` | 常用：`--workspace-dir <empty_dir>`、`--feature <name>` |

## 强门禁（开工/交付前）

- 开工前（要求 `write_scope` 已填写且互斥可判重）：  
  `python "<path-to-skill>/scripts/validate_package.py" <package> --path "<project-root>" --require-executable`
- 交付前（在开工门禁基础上要求 DONE 行追溯字段齐全 + `task_node_id` 全局不重复 + SSOT 不得残留 `HA_AUTO_DRAFT` 草稿区块）：  
  `python "<path-to-skill>/scripts/validate_package.py" <package> --path "<project-root>" --require-finalized`

## 二期增强入口（TREE / 子包）

| 你想做什么 | 最小命令 | 说明 |
|---|---|---|
| TREE 智能拆分（同包内） | `python "<path-to-skill>/scripts/continue_package.py" <package> --path "<project-root>" --smart-split-tree <task_node_id>` | 仅 `@plan_topology=TREE`；默认 dry-run；`--apply --yes` 才写入。可用 `--recommend heuristic|prompt`（`prompt` 会先读取 SSOT 真相源再推理拆分）；可用 `--split-profile tight|normal|deep`（默认 `tight`→`--max-children=3`）或 `--max-children` 显式覆盖（超出 profile 推荐区间会 warning）。 |
| 创建子方案包（可多级） | `python "<path-to-skill>/scripts/create_subpackage.py" <child_feature> --path "<project-root>" --parent-package <package> --parent-task-node-id <task_node_id> --parent-ledger-id <ledger_id>` | 默认 dry-run；`--apply --yes` 才创建并回写父包。支持 `--child-plan-topology FLAT|TREE` 与 `--no-update-parent-ledger` |

## 质量门禁（反西瓜六步，默认软约束）
- 口径与 v9 落点说明：`references/anti-watermelon-6steps.md`
- 汇总载体：`tracks/acceptance/release-gate.md`（只允许主控会话回写）
- （可选硬门禁，默认关闭）：  
  `python "<path-to-skill>/scripts/validate_package.py" <package> --path "<project-root>" --require-finalized --require-quality-gates`

## “评分”相关入口

- 评分口径见：`references/scoring.md`
- 写回评分并推进 Phase E 的最小动作：  
  1) 在 `manifest.md` 写入/更新 `@requirement_score`  
  2) 运行：`python "<path-to-skill>/scripts/advance_phase.py" <package> --path "<project-root>" --to E --score 9`

## PowerShell 提示（Windows）

表格中的命令均为单行，可直接在 PowerShell 执行；如你要多行排版，PowerShell 的续行符是反引号：`` ` ``（不是 bash 的 `\`）。
