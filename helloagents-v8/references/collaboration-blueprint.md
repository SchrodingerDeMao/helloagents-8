# 协作蓝图 SSOT（HelloAgents_v8）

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
2. 现有文档/契约（包括本目录协议文档：协作蓝图/交接协议/记忆层协议）
3. 项目代码 / 回执（脚本 ExecutionReport、测试输出、diff 等）
4. 通用经验

> 反幻觉门禁：任何“事实性信息”（接口/字段/枚举/配置 key/权限点/路径/类名等）若无法在 1~3 找到证据锚点，必须标记为“待确认”，不得当作结论传播。

## 1. 端到端流程图（固定链路）

说明：
- “统一记忆层”负责把已确认事实与冻结口径打包成可消费的 Context Pack（见 `memory-protocol.md`）。
- “交接”必须按事件协议执行（见 `handoff.md`），并附证据锚点。

```mermaid
flowchart TD
  M[统一记忆层（Context Pack v1）] --> O[Orchestrator（default）]

  O --> R[Researcher（ha_explorer_fast / ha_explorer_deep）]
  O --> P[Product Agent（ha_product）]
  O --> U[UI-Designer（ha_ui_designer）]
  O --> D[Docs-Writer（ha_docs_writer）]
  O --> T[Test Engineer（ha_test_engineer）]
  O --> PR[Prototype Reviewer（ha_prototype_reviewer）]
  O --> V[Review-Agent（ha_reviewer）]

  R --> O
  P --> O
  U --> O
  D --> O
  T --> O
  PR --> O
  V --> O

  O --> BE[Backend Developer（ha_lane_backend 或 ha_writer_backend）]
  O --> FE[Frontend Developer（ha_lane_frontend 或 ha_writer_frontend；owner=frontend）]
  O --> PW[Prototype Writer（ha_prototype_writer；owner=prototype_frontend）]

  BE --> O
  FE --> O
  PW --> O

  O -->|测试/验收通过| DONE[放行/交付]
  O -->|阻断/回归失败| O
```

## 2. 角色协作摘要

- 只记三层：`default` 负责编排、裁决、验收与共享状态源回写；只读角色负责收敛事实、风险与文档草案；writer / lane / prototype writer 负责授权写入。
- 角色级输入/输出/禁止项统一看 `multi_agent.md`；本文不再复制角色规则正文。

## 3. 阶段与门禁摘要

- 协作流程只看固定链路；阶段命名、阻断条件与 A/B/C/D 细则统一看 `package.md` 与 `state.md`。
- 本文只保留“先冻结、再发包、再验收”的协作摘要，不再重复阶段规则清单。

## 4. 失败回流

- 发生阻断时，先回主代理，再由主代理重新签发；子代理不得私自横跳阶段。
- 具体回流到 `EVALUATE / ANALYZE / DESIGN / DEVELOP` 的判定标准，统一以 `state.md` 与各阶段技能为准。

## 5. 交接与记忆层引用（强制）

- 统一交接协议：`handoff.md`
- 统一记忆层协议：`memory-protocol.md`
- 多代理协作指南：`multi_agent.md`
- 状态管理：`state.md`
