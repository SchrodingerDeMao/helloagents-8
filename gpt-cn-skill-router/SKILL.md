---
name: gpt-cn-skill-router
description: 全局技能路由协议（适用于任何对话）：在回复前必须执行，用于自动匹配并叠加执行相关技能（项目技能优先）。
---

<EXTREMELY-IMPORTANT>
你必须在回复任何用户消息之前，先完成“技能路由协议”。
只要存在 1% 的可能有技能适用，就必须读取并使用该技能；这不是可选项。
</EXTREMELY-IMPORTANT>

# 技能路由协议（必做）

## 0. 路由范围

- 全局技能目录：`C:\Users\Administrator\.codex\skills`
- 项目技能目录：`<项目根目录>\.codex\skills`

## 0.5 HelloAgents_v4 文档上下文预读取（若存在）

> 目标：当仓库已使用 HelloAgents 技能产出 `helloagents/` 文档时，先读“最小必要上下文”，避免在缺少背景的情况下误判改动点。

### 触发条件（满足其一即可）

- 当前项目根目录存在 `helloagents/`（或 `helloagents/plan/`、`helloagents/wiki/`）目录；且用户请求属于开发/维护类（修改/修复/新增/重构/联调/测试/回归/上线/方案/继续上次）。
- 用户显式提到：`helloagents`、`方案包`、`why/how/task`、`memories`、`CHANGELOG`、或 HelloAgents 命令（如 `~auto/~ship/~plan/~exec`）。

### 读取顺序（最小必要）

1. 项目概览：`helloagents/project.md`（若存在）。
2. 模块索引：`helloagents/wiki/overview.md`（若存在）。
3. 当前/最近方案包（若存在）：优先读取 `helloagents/plan/*/task.md`（必要时再补 `why.md/how.md`）；多个方案包并存时优先选择目录名时间戳最大的；读完 `task.md` 后优先关注未完成项（如 `[ ]`/`[?]`），作为继续工作的默认入口。
4. 按需补充（仅在用户问题命中时读取）：
   - 架构/模块边界：`helloagents/wiki/arch.md`
   - 接口契约：`helloagents/wiki/api.md`
   - 数据模型/数据库：`helloagents/wiki/data.md`
   - 回归证据/历史问题：`helloagents/wiki/memories/index.md` + 对应记忆体文档
   - 近期变更：`helloagents/CHANGELOG*.md`、`helloagents/history/index.md`

### 工具建议（对齐全局提示词）

- 优先用 `lsp-code-analysis-hardened`（若不存在则回退 `lsp-code-analysis`）或 `rg` 定位上述文件是否存在与候选方案包列表。
- 仅在用户显式要求，或 `lsp/rg` 无法覆盖时，再使用 `code-index`（此时首次调用需 `set_project_path`→`refresh_index`）。
- 再用 Desktop Commander 进行局部读取（`offset/length`），避免把整个知识库一次性塞进上下文。

> 注意：HelloAgents 文档用于快速理解上下文，但执行事实仍以代码为准；若文档与代码冲突，必须以代码为真相源并在回复中指出差异。

## 1. 选择顺序

1. 优先匹配“项目技能”（更贴近当前仓库真相源与约束）。
2. 若项目技能未命中，再匹配“全局技能”。

## 2. 匹配规则（最小必要）

- 先阅读技能的 `name/description` 判断是否相关。
- 一旦判断“可能相关”，必须读取该技能全文并严格执行。
- 多个技能同时相关：允许同时命中并叠加执行，按“更具体 → 更通用”的顺序执行，并在回复中说明命中列表。

### 2.1 端侧/语言快速匹配（建议优先使用）

- 优先项目技能：若项目 `.codex/skills` 下存在更具体的同类技能（常见命名：`<project>-java-springboot-sop` / `<project>-frontend-vue-vben-sop` / `<project>-fullstack-change-orchestrator`），优先命中它；否则再使用全局同类技能。
- Java/后端线索：出现 `.java`、Spring Boot、Controller/Service/Mapper、MyBatis(-Plus)、DTO/VO/DO、Maven → 命中（项目优先）`*-java-springboot-sop`，兜底 `java-springboot-sop`。
- 前端线索：出现 `.vue/.ts/.tsx/.js`、Vue/Vite/Vben、路由/菜单/权限、data.ts、表单 schema → 命中（项目优先）`*-frontend-vue-vben-sop`，兜底 `frontend-vue-vben-sop`。
- 同时命中 Java 与前端：先命中（项目优先）`*-fullstack-change-orchestrator`，兜底 `fullstack-change-orchestrator`，再叠加执行前后端技能。

### 2.1.1 业务域快速匹配（固定资产/ERP 一类项目）

- 业务线索：出现“固定资产、普通物资、采购入库、统一入库、库存、批次、台账、生命树、领用、借用、转移、退库、报废、审批中心、OA、BizTypeEnum、库存预警、报表/报表中心”等任一关键词，或出现模块标识（如 `PURCHASE_IN`、`INBOUND_`、`ASSET_`、`APPROVAL_CENTER`、`INVENTORY_OUT` 等）。
- 命中策略：若项目 `.codex/skills` 下存在 `*-fixed-asset-docs-index` 与/或 `*-fixed-asset-sop`，则必须优先命中并叠加执行：
  - `*-fixed-asset-docs-index`：先给出“必读文档清单 + 查询线索”，解决“只输需求不知道读什么”的问题。
  - `*-fixed-asset-sop`：再按真相源优先级对齐字段/接口/状态/表结构，禁止脑补。
- 与端侧技能协作：若同时命中前端/后端/全栈编排技能，上述业务域技能作为“前置”先执行，再进入编码与联调。

### 2.1.2 搜索/资料检索快速匹配（网页/问答）

- 若用户显式点名 `$grok-search-codex-proxy`，或提问中明确写“使用 grok 搜索”：必须命中并使用 `grok-search-codex-proxy`，并遵守其“只用 grok-search、不自动降级”的强约束。
- 若用户希望“可追问”的问答式检索（例如出现 `huge-ai-search`、`$huge-ai-search`、`追问搜索`、`问答搜索`、`先搜一下原因` 等线索）：必须命中并使用 `huge-ai-search`。

### 2.1.3 LSP 语义导航技能优先级（强制）

- 当任务意图命中“定义/引用/实现/符号/大纲/语义导航”时，优先命中 `lsp-code-analysis-hardened`。
- 若仓库或全局未安装 `lsp-code-analysis-hardened`，自动回退到 `lsp-code-analysis`。
- 除非用户显式要求，否则不要把 `code-index` 作为 LSP 语义导航的默认入口。

### 2.2 知识库参考要求

- 若命中的技能包含“知识库参考/真相源”章节，必须先按其建议阅读顺序完成对齐，再进入编码或文件修改。

### 2.3 示例（帮助自检）

- 需求只涉及后端：改 `*.java` / Controller / Service / Mapper → 命中 `java-springboot-sop`
- 需求只涉及前端：改 `*.vue` / `data.ts` / 路由菜单 → 命中 `frontend-vue-vben-sop`
- 需求同时涉及前后端：明确“联调/前后端都要改” → 命中 `fullstack-change-orchestrator` + 叠加前后端技能

## 3. 执行约束（与全局提示词对齐）

- 真相源优先级：用户指令/约定 → 文档/README/设计说明 → 代码实现 → 通用经验。
- 禁止脑补：文档/代码未出现的字段、接口、状态、配置，一律先说明未找到并提问确认。
- MCP 选择：规划→Sequential；最新信息/官方链接→grok-search（失败再 ddg-search）；可追问问答式检索/排查→huge-ai-search；文档/API→Context7；代码语义导航→lsp-code-analysis-hardened（若不存在则 lsp-code-analysis）；文件/文本定位→rg（必要时显式 code-index）；精读/修改→Desktop Commander。
- 单轮单工具：每轮最多使用 1 种外部 MCP；确需多种时必须串行并说明理由。
- LSP 启动根路径约束（强制）：
  - `lsp server start` 与 `lsp ... --project` 必须使用“可被语言服务识别的具体项目根”（例如 `apps/web-antd`、`services/api`），禁止默认使用仓库聚合根（如 monorepo 顶层）直接启动。
  - 若使用仓库聚合根出现 `/create 404` 或 `No LSP client found for path`，必须立刻改用子项目根重试，并在回复中给出可直接复用的启动命令。
  - 对 monorepo 场景，优先通过 `package.json`/`tsconfig.json`/`pyproject.toml`/`pom.xml` 等语言入口文件定位项目根后再启动。
- 运行环境声明约束（强制）：
  - 回答 LSP/CLI 运行位置时，必须明确“当前运行在 Windows 还是 WSL”，并给出进程证据路径（如 `...\\uv\\tools\\lsp-cli\\Scripts\\python.exe`）。
  - 未经验证不得声称“运行在 WSL”；若需切到 WSL，必须明确说明是“切换后的新配置”，不是当前默认状态。

## 4. 回复格式要求

每次对话的最终回复必须包含：
- 命中技能：列出本轮使用的技能（若无则写“无命中技能”）
- 真相源：列出本轮依赖的文档/代码路径
- 验证步骤：给出最小可执行的验证方式
- 工具调用简报：若使用 MCP，按全局规范输出
