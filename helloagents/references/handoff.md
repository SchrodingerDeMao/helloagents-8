# 统一交接协议（HelloAgents v9，可选）

> 目的：把“谁把什么交给谁、需要满足什么门禁、失败回流到哪里”标准化，降低多会话协作摩擦。  
> 说明：v9 的并行方式是“多会话认领 ledger + write_scope”，不是 multi-agent 并行；本协议面向会话/人之间交接。

## 0. 总则（强制）

1) 交接必须基于 `references/memory-protocol.md`（Context Pack v1）。  
2) 交接必须显式声明 `write_scope`，禁止“默认大家都能改”。  
3) 共享保留文件默认只允许主控会话串行回写：  
   - `manifest.md` / `outputs/task.md` / `tracks/acceptance/release-gate.md` / `ledgers/index.md`
4) 事实性信息必须带证据锚点；没有锚点就只能进入 `open_questions`。  
5) 禁止静默兜底（吞错/假成功/mock）；失败应显式暴露并回流。

## 1. 三种交接包（packet types）

> packet 是“交接意图的结构化载体”。可以用 YAML/JSON/Markdown 表格表达，只要字段齐全且可复核。

### 1.1 `scope_packet`（范围收敛包）

用于：让接收方在明确范围内定位事实/入口/影响面，不做改动。

最小字段：

- `packet_type: scope_packet`
- `packet_id`
- `producer` / `consumer`
- `objective`：单一目标
- `files_or_dirs`：允许阅读范围
- `must_find`：必须找到的锚点（入口、关键字段、门禁点…）
- `stop_conditions`：停止条件
- `required_output`：至少包含 `结论/证据/未确认`

### 1.2 `review_packet`（风险审查包）

用于：让接收方输出风险、回归关注点、阻断项（只读）。

最小字段：

- `packet_type: review_packet`
- `packet_id`
- `objective`
- `scope_files`：审查范围（可引用 git diff 或文件清单）
- `review_focus`：正确性/安全性/回归/可维护性…
- `severity_scale`：`low|medium|high`
- `required_verdict`：`block|warn|pass`

### 1.3 `write_packet`（写入执行包）

用于：让接收方在明确 `write_scope` 内落地实现与台账回写。

最小字段：

- `packet_type: write_packet`
- `packet_id`
- `objective`
- `package` / `ledger_id`
- `write_scope`：与 ledger 一致
- `constraints`：禁止项（例如“不得修改保留文件”）
- `acceptance`：最小验收方式（命令/截图/日志/对账）
- `fail_back_to`：失败回流落点（如 `producer`）

## 2. 推荐交接流程（v9 友好）

1) 主控会话先冻结 SSOT 与 `@requirement_score`（达到 Phase E+ 门禁）。  
2) 按模块拆分 ledger：每个会话只认领 1 本 `ledgers/**/ledger.csv`，并填写 `write_scope`。  
3) 交接时用 `Context Pack v1 + write_packet` 明确执行边界与验收方式。  
4) 提交前用 `check_write_scope_diff.py` 做越界检查（需要在 git 仓库内运行）。  

