# 统一记忆层协议（HelloAgents v9，可选）

> 目的：定义一套“可被下游消费”的上下文包结构，用于**多会话/多人协作**时的稳定交接与回归证据入口。  
> 说明：本协议是增强件，不参与 v9 脚本门禁；真相源仍以 SSOT 与 ledger 为准。

## 1. Context Pack v1（最小可消费结构）

> 该结构用于：会话 A → 会话 B（或人 → 人）交接时，保证输入可复核、可追溯、可执行。

### 1.1 字段定义（建议）

- `meta`
  - `session_id`：会话标识（字符串）
  - `package`：方案包路径或名称（如 `helloagents/plan/202603201530_feature`）
  - `ledger_id`：本次认领台账（如 `frontend/static`；未知可为空）
  - `timestamp`：生成时间（ISO8601 或 `YYYY-MM-DD HH:mm:ss`）
  - `source_priority`：真相源优先级（固定：用户指令 > 已冻结 SSOT > 代码/回执 > 经验）
- `facts`：已确认事实（必须带证据锚点）
  - 每条：`{ id, text, source_anchor }`
- `contracts`：已冻结口径（字段/状态/流程/验收）
  - 每条：`{ id, domain, text, source_anchor, decision_id }`
- `open_questions`：未决项（不得伪装成事实）
  - 每条：`{ id, question, owner, needed_evidence }`
- `decisions`：关键决策清单（引用 `references/decision-id.md`）
  - 每条：`{ decision_id, summary, rationale, source_anchor, supersedes }`
- `execution`：执行边界（强烈建议填写）
  - `write_scope`：允许写入的路径清单（与 ledger 中一致，`|` 分隔）
  - `reserved_paths_policy`：对保留文件的写入策略（默认：仅主控会话可写）
- `deliverables`：期望产物（文件/证据/回执）
  - 每条：`{ text, path_hint }`

### 1.2 最小示例（可复制）

```json
{
  "meta": {
    "session_id": "S-20260320-0001",
    "package": "helloagents/plan/202603201530_feature-x",
    "ledger_id": "frontend/static",
    "timestamp": "2026-03-20 15:30:00",
    "source_priority": "user > SSOT > code/receipts > experience"
  },
  "facts": [
    {
      "id": "F-001",
      "text": "当前包已推进到 Phase E，已启用 frontend/static 与 backend/implementation",
      "source_anchor": "helloagents/plan/202603201530_feature-x/manifest.md"
    }
  ],
  "contracts": [
    {
      "id": "C-001",
      "domain": "data",
      "text": "interaction-model 中冻结了状态迁移与幂等策略",
      "source_anchor": "helloagents/plan/202603201530_feature-x/tracks/data/interaction-model.md",
      "decision_id": "202603201530_feature-x#D001"
    }
  ],
  "open_questions": [
    {
      "id": "Q-001",
      "question": "是否允许批量操作？上限是多少？",
      "owner": "product",
      "needed_evidence": "业务方确认或需求文档锚点"
    }
  ],
  "decisions": [
    {
      "decision_id": "202603201530_feature-x#D001",
      "summary": "批量操作采用后端聚合接口，避免前端 N+1",
      "rationale": "减少对接复杂度与性能风险",
      "source_anchor": "tracks/data/interaction-model.md#批量处理",
      "supersedes": []
    }
  ],
  "execution": {
    "write_scope": "src/frontend/|src/api/",
    "reserved_paths_policy": "manifest/outputs/task/release-gate/ledgers/index 仅主控会话可写"
  },
  "deliverables": [
    { "text": "完成静态页骨架与路由接入", "path_hint": "src/frontend/" },
    { "text": "补齐最小回归步骤与证据", "path_hint": "ledgers/test/frontend-acceptance/ledger.csv" }
  ]
}
```

## 2. 禁止项（强制）

1) 无 `source_anchor` 的事实禁止进入 `facts/contracts/decisions`（应进入 `open_questions`）。  
2) 未确认项禁止写成“已完成/已冻结”。  
3) 不要在 pack 里写入敏感信息（账号/密码/token）；用脱敏或引用方式替代。

