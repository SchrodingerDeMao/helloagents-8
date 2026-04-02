# 模板服务（HelloAgents_v8）

> 目的：把“模板选择 → 落地到文件 → 质量检查/降级”集中管理，避免在多个 SKILL 中重复。

## 1. 路径基准

> 与 `../rules/tools.md` 保持一致。

```yaml
SKILL_ROOT: helloagents-v8/
TEMPLATE_DIR: {SKILL_ROOT}/helloagents-v8-templates/
WORKSPACE_DIR: <项目根目录>/helloagents/
```

## 2. 模板清单（按落点）

| 模板文件 | 典型落点 | 用途 |
|---|---|---|
| `output-format.md` | （不落盘） | 阶段输出 SSOT |
| `planv2-manifest-template.md` | `helloagents/plan_v2/.../manifest.md` | v2 方案包元信息入口 |
| `planv2-track-*.md` / `planv2-track-*.mmd` | `helloagents/plan_v2/.../tracks/**` | v2 冻结轨道真相源 |
| `planv2-output-why-template.md` | `helloagents/plan_v2/.../outputs/why.md` | v2 输出视图：变更提案 |
| `planv2-output-how-template.md` | `helloagents/plan_v2/.../outputs/how.md` | v2 输出视图：技术设计 |
| `planv2-output-task-template.md` | `helloagents/plan_v2/.../outputs/task.md` | v2 输出视图：任务清单（阶段 A/B/C/D + 多级编号规则基线） |
| `planv2-track-implementation-document-link-matrix-template.md` | `helloagents/plan_v2/.../tracks/implementation/document-link-matrix.md` | v2 条件增强轨道：登记新增真相源的回链、依赖图与影响面 |
| `plan-why-template.md` | `helloagents/plan/.../why.md` | v1 兼容：方案包为什么改 |
| `plan-how-template.md` | `helloagents/plan/.../how.md` | v1 兼容：方案包怎么改 |
| `plan-task-template.md` | `helloagents/plan/.../task.md` | v1 兼容：方案包做什么/验收 |
| `changelog-template.md` | `helloagents/CHANGELOG.md` | 变更日志 |
| `history-index-template.md` | `helloagents/history/index.md` | 变更历史索引 |
| `project-template.md` | `helloagents/project.md` | 项目技术约定 |
| `wiki-*-template.md` | `helloagents/wiki/*.md` | wiki 文档族 |
| `version-source-map.md` | （按需引用） | 版本号定位参考 |

## 3. 使用前检查（必做）

1. **模板文件存在**：使用前先确认 `TEMPLATE_DIR` 下对应文件存在。
2. **目标目录存在**：落盘前先确认目标目录存在（不存在则创建）。
3. **模板缺失的降级**：
   - 优先：提示用户修复/补齐模板文件。
   - 必须继续时：允许 AI 按“最小可用结构”手动生成，并在输出中明确标注“模板缺失，已降级生成”。

## 4. 落地质量门禁（最小）

- **方案包**：v2 默认校验 `manifest + tracks + outputs`；v1 兼容校验 `why/how/task` 三文件存在且非空；任务视图至少 1 条任务或明确写明概述型无执行任务。
- **条件增强轨道**：若方案包命中文档回链矩阵触发条件，则应存在 `tracks/implementation/document-link-matrix.md`，且该文件必须同时接入 `outputs/how.md` 与 `tracks/implementation/write-packets.md`。
- **CHANGELOG / history**：链接指向存在的方案包（`plan_v2/` 默认，`plan/` 仅 v1 兼容）或 `history/`，避免悬空链接。
- **wiki**：`wiki/overview.md` 的“快速链接”应能导航到 `project/arch/api/data/memories/history/CHANGELOG`。

## 4.1 模板缺失时的脚本口径

- `create_package.py`：模板缺失时应立即报错并停止脚本路径，不允许静默回退到脚本内置默认模板。
- `validate_package.py`：若模板缺失，仅章节提示类校验允许降级为 warning；结构、门禁与真相源校验仍继续执行。

## 5. 与脚本的集成点

- 脚本模式（`SCRIPTS_ENABLED=true`）下，`../../scripts/create_package.py` / `../../scripts/upgradewiki.py` / `../../scripts/validate_package.py` 会依赖 `../../helloagents-v8-templates/`。
- 无脚本模式：按 `../rules/noscript.md` 的手动流程执行（仅做文件系统动作，内容仍按模板落地）。
