# 命令路由（HelloAgents_v6）

## 命令总览

| 命令 | 路径 | 说明 |
|---|---|---|
| `~auto` | evaluate → (tweak 或 analyze→design→develop) | 全授权执行 |
| `~ship` | evaluate → (tweak 或 analyze→design→develop) | 闭环交付执行（同步知识库 + 记忆体 + 本地 commit） |
| `~plan` | evaluate → (analyze) → design | 生成方案包 |
| `~plan2csv` | design/develop | 方案包导出为 `issues/*.csv`（默认最新包，可指定路径） |
| `~exec` | develop | 执行已有方案包 |
| `~init` | kb | 初始化知识库 |
| `~upgrade` | kb | 升级知识库结构 |
| `~clean` | package | 清理遗留方案包 |
| `~test` | develop | 执行测试 |
| `~review` | develop | 代码审查 |
| `~commit` | commit | 本地提交（需确认，可选推送） |
| `~validate` | kb/package | 校验知识库与方案包 |
| `~rollback` | develop/package | 回滚最近变更 |
| `~help` | current stage | 显示命令帮助 |

## 中文意图速查（无需 `~` 命令）

> 说明：显式 `~命令` 永远优先；以下仅用于“用户用中文表达意图但没写命令”的场景。

| 中文表述（示例） | 推荐路由 | 备注 |
|---|---|---|
| “先评估一下/打分/评审/需求澄清” | `evaluate` | 默认不读代码 |
| “需求已确认/按当前口径继续/不用再追问/收口定稿（仅指不再追问）” | `analyze` | 强制进入证据/上下文收集（读知识库+代码锚点），但**不**自动写业务代码 |
| “帮我出方案/生成方案包/写 why-how-task/技术方案（先别实现）” | 等价 `~plan` | `evaluate → analyze → design`，并在 design 结束后强制“硬化 + validate” |
| “导出总台账/plan 转 issues csv/生成可执行 csv” | 等价 `~plan2csv` | 默认使用最新方案包，可传入指定包路径 |
| “开始实现/直接改代码/修复并提交” | `develop` | 仍需显式授权“确认开始实现”或用 `~auto/~ship` |

## 三类“确认/收口”概念（避免混淆）

1. **需求确认**：停止追问，进入证据/上下文收集与方案设计（`analyze/design`）。
2. **最终收口定稿（执行门禁）**：`why.md` 需 `@final_confirm=YES（已收口定稿，仅按此口径执行）` 且 why/how/task 不得存在 `[?]` 等未确认项；推荐在执行前用 `validate_package.py --require-finalized` 校验。
3. **确认开始实现**：INTERACTIVE 模式写业务代码前的授权短语；`~auto/~ship` 视为已授权。

## 优先级

1. 显式 `~命令` 优先于语义路由。
2. 无命令时按自然语言走 `evaluate`。

## 错误处理

- 命令不识别：输出帮助并保留当前状态。
- 前置条件不满足：提示缺失条件并给出下一步。

## 命令细则

- `~commit`：见 `references/functions/commit.md`
