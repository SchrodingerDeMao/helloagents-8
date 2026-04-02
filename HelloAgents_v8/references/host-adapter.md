# Core / Host Adapter 边界（HelloAgents_v8）

> 目的：把 **HelloAgents_v8（core/产品）** 与 **宿主环境策略（host adapter）** 解耦，避免把某个宿主的路由器、工具约束、开关名、配置路径写死到 core 口径中，从而导致“口径漂移/冲突/多点同文案维护”。

## 1. 定义

- **core（产品）**：HelloAgents_v8 的方法论与可执行资产
  - `plan_v2` 方案包结构（`manifest + tracks + outputs`）
  - 17 条 tracks 与门禁顺序（Pre-mortem → DoD → 契约/追溯矩阵 → UAT → Release Gate → Postmortem）
  - `scope_packet / review_packet / write_packet` 等交接包口径
  - `create_package.py / harden_package.py / validate_package.py / export_plan_to_issues_csv.py / sync_task_and_csv_status.py` 等“宿主无关”的脚本能力

- **host adapter（宿主适配层）**：把 core 能力落到某个宿主运行时（Codex/Claude/Gemini/自研壳等）
  - “技能路由/技能匹配”机制（例如：先路由再执行主流程）
  - 工具策略与限制（如“单轮单工具”、是否允许并发包装器、网络/文件权限）
  - 多代理开关与 API（例如：如何启用、如何 spawn、如何批量扇出）
  - 宿主配置路径与默认目录（例如：配置文件位置、skills/agents 的安装路径）

## 2. 能力契约（core 只引用抽象能力，不绑定宿主名字）

| 抽象能力（core 口径） | 说明 | Codex 示例（adapter） |
| --- | --- | --- |
| `skill_router` | 在回复前进行技能匹配/路由 | `gpt-cn-skill-router`（可选） |
| `parallel_tools_wrapper` | 同一轮只读并发包装器（如支持） | `multi_tool_use.parallel` |
| `multi_agent_enable` | 启用多代理/roles 的方式 | `[features].multi_agent = true`（或宿主等价开关） |
| `agent_spawn_one` | 启动单个子代理 | `spawn_agent` |
| `agent_spawn_batch` | 批量扇出（CSV fan-out） | `spawn_agents_on_csv` |
| `project_indexer` | 项目索引/定位工具 | `code-index`（或等价） |
| `file_ops` | 精读/编辑文件工具 | Desktop Commander（或等价） |
| `run_command` | 运行脚本/测试/构建 | `exec_command`（或等价） |

> 约束：core 文档与模板中，除非明确标注“adapter 示例”，否则不要出现右侧的宿主专有名词/开关名/路径名。

## 3. 冲突处置（推荐规则）

当 core 与宿主策略冲突（例如：core 模板要求 emoji，但宿主禁止 emoji）：

1. **以宿主策略为准**（避免运行时硬失败或不合规输出）。
2. core 保留“字段/段落顺序”与“可追溯信息”（做了什么、改了哪些文件、如何验证）。
3. 将差异固化到 adapter 文档/配置中，避免在 core 多处散落“例外口径”。

## 4. 发布建议（最小拆包）

- core 包：`HelloAgents_v8/**`（不含宿主侵入式安装器/配置注入逻辑时最理想）
- Codex adapter 包：`helloagents-v8-codex-adapter/**`（含 Codex 配置片段、安装/升级说明、与路由器对接示例）

> 备注：若短期无法移动 installer 脚本，至少把它明确标记为 adapter 责任，并避免在 core 主文档中把它写成“必须步骤”。
