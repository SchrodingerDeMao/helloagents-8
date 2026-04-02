# 协作蓝图 SSOT（HelloAgents_v7）

> 目的：把“像一支专业制作团队那样推进项目”的协作链路固化为单一真相源（SSOT），用于跨会话/多代理一致执行与验收。

## 内容一览

- SSOT 优先级（强制）
- 1. 端到端流程图（固定链路）
- 2. 角色职责矩阵（谁负责什么/不负责什么）
- 3. 阶段门禁（准入/阻断）
- 4. 失败回流（强制落点）
- 5. 交接与记忆层引用（强制）

## SSOT 优先级（强制）

1. 用户指令 / 约定（当前对话）
2. 协议文档（本目录下的 SSOT：协作蓝图/交接协议/记忆层协议）
3. 项目代码 / 回执（脚本 ExecutionReport、测试输出、diff 等）
4. 通用经验

> 反幻觉门禁：任何“事实性信息”（接口/字段/枚举/配置 key/权限点/路径/类名等）若无法在 1~3 找到证据锚点，必须标记为“待确认”，不得当作结论传播。

## 1. 端到端流程图（固定链路）

说明：
- “统一记忆层”负责把已确认事实与冻结口径打包成可消费的 Context Pack（见 `references/memory-protocol.md`）。
- “交接”必须按事件协议执行（见 `references/handoff.md`），并附证据锚点。

```mermaid
flowchart TD
  M[统一记忆层（Context Pack v1）] --> O[Orchestrator（default）]

  O --> R[Researcher（ha_explorer_fast / ha_explorer_deep）]
  O --> D[Docs-Writer（ha_docs_writer）]
  O --> V[Review-Agent（ha_reviewer）]
  O --> P[Product Agent（ha_product）]

  R --> O
  D --> O
  P --> O

  O -->|评审输入| V
  V -->|驳回/阻断| O
  V -->|评审通过| UI[UI-Designer（ha_ui_designer）]
  V -->|评审通过| BE[Backend Developer（ha_lane_backend 或 ha_writer_backend）]

  UI --> FE[Frontend Developer（ha_lane_frontend 或 ha_writer_frontend）]
  BE --> FE

  FE --> T[Test Engineer（ha_test_engineer）]
  T -->|放行| DONE[放行/交付]
  T -->|阻断/回归失败| O
```

## 2. 角色职责矩阵（谁负责什么/不负责什么）

| 角色 | 负责什么 | 不负责什么 | 输入 | 输出 | 下一跳 |
| --- | --- | --- | --- | --- | --- |
| `default`（Orchestrator） | 调度中心 + 裁决中心：收敛上下文、决策定稿、分发写入包、串行验收/测试/提交、更新 SSOT | 把未确认事实当结论；把口径变更下放给写入角色 | Context Pack、子代理回传、用户确认 | 决策/写入包/验收结论 | 全部（按阶段） |
| `ha_explorer_fast` | 范围收敛：快扫锚点、引用分布、入口定位 | 深挖 3+ 条调用链；风险定级；写入文件 | scope/关键词 | 范围收敛结果 + 证据锚点清单 | `default` |
| `ha_explorer_deep` | 范围收敛补充：仅在主代理要求时深挖 1-2 条关键链路（调用链/权限链路/边界条件） | 擅自扩范围；风险裁决；写入文件 | 主代理指定 scope | 关键链路证据锚点 | `default` |
| `ha_docs_writer` | 把结论整理为可粘贴到 `tracks/*` 的结构化段落 | 直接改 `outputs/*`；编造契约 | 证据锚点/结论 | 可粘贴段落 + 待确认清单 | `default` |
| `ha_reviewer` | 风险报告器：安全/正确性/回归风险审查与阻断建议 | 直接改代码；绕过门禁；替主代理做最终裁决 | 方案/关键改动点 | 风险分级 + 阻断项 + 裁决建议 | `default` |
| `ha_product` | 产品范围、验收口径、成功指标补齐 | 编造接口/字段/权限点；改代码 | 需求描述/证据 | PRD/验收点/待确认 | `default` |
| `ha_ui_designer` | UX 流程、页面状态、视觉规范建议（可验收） | 编造后端契约/权限规则；改代码 | 页面入口/字段展示证据（如需） | UX/UI 建议 + 待确认 | `default` |
| `ha_test_engineer` | 测试矩阵、回归范围、阻断风险建议 | 声称已通过但无证据；跑测试命令 | 改动点/风险点 | 测试计划 + 阻断建议 | `default` |
| `ha_lane_backend` / `ha_lane_frontend` | 唯一写入执行者（按 lane 所有权）：按 lane worklist 并行实现各自任务，回传最小补丁 | 改共享契约/SSOT；跑测试；抢占 MAIN 串行资源；替主代理做口径裁决 | lane worklist（只读） | 最小补丁 + 自检证据 | `default` |
| `ha_writer_backend` / `ha_writer_frontend` | 唯一写入执行者（按写入包）：受控并行写入，严格按写入包落地 | 扩范围/改口径/跑测试 | 写入包 | 写入结果 + 自检证据 | `default` |
| `monitor` | 等待/轮询/进度摘要 | 写入文件；大范围扫描 | 监控目标 | 进度摘要 | `default` |

> 强制门禁：任何代码/配置写入只能由 `default` 或已获授权且文件所有权明确的 `ha_writer_* / ha_lane_*` 执行；其他角色一律禁止写入。

## 3. 阶段门禁（准入/阻断）

> 阶段定义与流转以 `references/state.md` 为准；多代理分层以 `references/multi_agent.md` 为准。

### 3.1 `EVALUATE`（需求评估）
- 准入：仅基于用户输入，不扫描代码。
- 阻断：评分门禁不通过 → 回到追问/澄清。
- 输出：评分、追问清单、是否进入 `ANALYZE`。

### 3.2 `ANALYZE`（项目分析）
- 准入：需求口径已停止追问（或用户明确“按当前口径继续”）。
- 阻断：关键事实无证据锚点 → 先补“定位/确认任务”。
- 输出：影响面清单、证据锚点、待确认项。

### 3.3 `DESIGN`（方案设计）
- 准入：`ANALYZE` 完成且证据锚点可追溯。
- 阻断：方案包未 harden/validate 或存在未收口的关键 `[?]` → 不进入实现。
- 输出：why/how/task（tracks 落盘）+ 可执行任务清单（必要时导出 issues CSV）。

### 3.4 `DEVELOP`（开发实施）
- 准入：用户已“确认开始实现”（交互模式）或显式 `~auto/~ship`（自动模式）。
- 阻断：写入包不完整、文件所有权冲突、测试回归失败。
- 输出：最小补丁、回归结果、SSOT 更新（wiki/CHANGELOG/记忆体按交付模式）。

## 4. 失败回流（强制落点）

| 失败类型 | 触发点 | 回流落点 | 处理原则 |
| --- | --- | --- | --- |
| 评分失败 | `EVALUATE` | `EVALUATE` | 继续追问，明确范围/约束后再进 `ANALYZE` |
| 评审失败/阻断 | `DESIGN` / `DEVELOP` | `DESIGN`（必要时回到 `ANALYZE`） | 先补证据与口径对齐，再重新评审 |
| 测试失败/回归失败 | `DEVELOP` | `DEVELOP`（必要时回到 `DESIGN`） | 先定位最小复现与根因，禁止“拍脑袋改” |
| 验收失败（口径不符） | `DEVELOP` 交付前 | `DESIGN` | 回到 why/how/task 口径定稿，再修实现 |

## 5. 交接与记忆层引用（强制）

- 统一交接协议：`references/handoff.md`
- 统一记忆层协议：`references/memory-protocol.md`
- 多代理协作指南：`references/multi_agent.md`
- 状态管理：`references/state.md`
