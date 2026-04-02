# 统一记忆层协议（HelloAgents_v8）

> 目的：定义一套“可被下游消费”的上下文包结构，让多代理协作具备一致的输入/输出边界与可追溯证据。

## 1. Context Pack v1（统一结构）

> 该结构用于：memory-layer → orchestrator，以及 orchestrator → 子代理的最小可消费输入。

### 1.1 结构定义（字段与约束）

- `meta`
  - `session_id`：会话标识（字符串）
  - `task_id`：任务标识（字符串，允许为空）
  - `timestamp`：生成时间（ISO8601）
  - `source_priority`：真相源优先级（固定：用户指令 > 现有文档/契约（含协议文档） > 代码/回执 > 经验）
- `facts`（已确认事实，必须带证据锚点）
  - 每条：`{ id, text, source_anchor }`
- `contracts`（已冻结口径：接口/字段/状态/错误码/权限点）
  - 每条：`{ id, domain, text, source_anchor, decision_id }`
- `open_questions`（未决项）
  - 每条：`{ id, question, owner, needed_evidence }`
- `decisions`（决策清单）
  - 每条：`{ decision_id, summary, rationale, source_anchor, supersedes }`
- `handoff_payload`（下游可直接消费的最小输入容器；正式交接时必须实例化为 `scope_packet | review_packet | write_packet`）
  - `packet_type`：目标正式包类型
  - `scope`：本轮检索/实现范围
  - `goals`：目标列表
  - `constraints`：约束列表
  - `deliverables`：期望产物（如 tracks 目标文件、补丁目标文件）

### 1.2 示例（可复制粘贴）

```json
{
  "meta": {
    "session_id": "S-20260303-0001",
    "task_id": "T-helloagents-v8-blueprint",
    "timestamp": "2026-03-03T00:00:00Z",
    "source_priority": "user > protocol > code/receipts > experience"
  },
  "facts": [
    { "id": "F-001", "text": "multi_agent 已启用且 roles 已配置", "source_anchor": "./multi_agent.md#1-可用性门禁" }
  ],
  "contracts": [
    { "id": "C-001", "domain": "output-format", "text": "子代理输出必须含【结论】【证据】【缺失/未确认】", "source_anchor": "../../helloagents-v8-codex-adapter/examples/agents/ha-docs-writer.toml", "decision_id": "D-OUTPUT-001" }
  ],
  "open_questions": [
    { "id": "Q-001", "question": "jobs: spawn_agents_on_csv 在当前运行模式是否可用？", "owner": "default", "needed_evidence": "运行环境能力说明或一次冒烟验证回执" }
  ],
  "decisions": [
    { "decision_id": "D-OUTPUT-001", "summary": "统一输出模板为通用模板+角色例外模板", "rationale": "便于交接文件消费，减少上下文污染", "source_anchor": "../../helloagents-v8-codex-adapter/examples/agents/ha-docs-writer.toml", "supersedes": [] }
  ],
  "handoff_payload": {
    "packet_type": "scope_packet",
    "scope": "../../helloagents-v8-codex-adapter/examples/agents/*.toml",
    "goals": ["对齐输出模板", "避免角色间口径冲突"],
    "constraints": ["禁止脑补", "写入必须由 default 验收"],
    "deliverables": ["统一后的 agents 示例文件", "交接协议与记忆层协议 SSOT"]
  }
}
```

## 2. 禁止项（强制）

1. **无来源锚点事实禁止入包**：`facts/contracts/decisions` 里每条都必须有 `source_anchor`。
2. **过期决策禁止覆盖新决策**：新决策必须在 `decisions.supersedes` 声明覆盖关系。
3. **未确认项禁止标记为“已确认”**：必须进入 `open_questions`，并注明 `owner/needed_evidence`。

## 3. 与交接协议的关系

- 所有交接事件的 `required_input/required_output` 都以本协议为结构约束（见 `handoff.md`）。
- `handoff_payload` 是上位输入容器；正式交接时必须选定 `scope_packet / review_packet / write_packet` 之一，并补齐 `handoff_id`、`gate_rule`、`fail_back_to` 等包头字段。
- 子代理输出中的证据锚点必须能映射回 `facts/contracts` 的 `source_anchor`。

