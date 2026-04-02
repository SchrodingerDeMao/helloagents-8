---
name: helloagents-v8-kb
description: 知识库管理阶段：用于初始化、同步、审计与上下文读取，确保 `helloagents/wiki/*` 与代码保持一致。Use when 需要创建、补齐或校验知识库内容。
---

# 知识库管理（KB）

## 知识库结构

```text
helloagents/
├── CHANGELOG.md
├── CHANGELOG_{YYYY}.md（可选：大型项目按年分片）
├── project.md
├── wiki/
│   ├── overview.md
│   ├── arch.md
│   ├── api.md
│   ├── data.md
│   ├── memories/
│   │   ├── index.md
│   │   └── <module>/<id>.md
│   └── modules/<module>.md
├── plan_v2/YYYYMMDDHHMM_<feature>/
│   ├── manifest.md
│   ├── tracks/**
│   └── outputs/{why,how,task}.md
├── plan/YYYYMMDDHHMM_<feature>/（v1 兼容，只用于兼容读取 / 迁移）
│   ├── why.md
│   ├── how.md
│   └── task.md
└── history/
    ├── index.md
    └── YYYY-MM/YYYYMMDDHHMM_<feature>/
```

## 核心原则

1. 代码是执行事实来源，但不改变全局真相源优先级：仍遵循“用户指令 > 现有文档/契约 > 代码与测试 > 通用经验”；仅当文档与代码不一致且本轮目标不是修复代码时，才默认以代码现状为同步依据。
2. 文档必须反映代码真实状态。
3. 只做最小必要更新，避免无关重写。
4. `helloagents/wiki/modules/` 优先做“索引型文档”，避免复制大段业务细节（详情沉淀在方案包与记忆体）。
5. 方案包新增真相源时，依赖传播与同步边界必须可追溯；命中文档回链矩阵触发条件时，需同步维护 `tracks/implementation/document-link-matrix.md`。

## 可选开关：`KB_CREATE_MODE`

> 用途：控制“知识库结构”是否自动创建/补齐，避免在你只想改代码时产生过多文档副作用。

- `0=OFF`：不自动创建/重建知识库结构（仅在用户显式 `~init/~upgrade` 或明确同意时执行）
- `1=ON_DEMAND`（默认）：知识库缺失时只提示 `~init`，不自动创建
- `2=ON_DEMAND_AUTO_FOR_CODING`：在编码/交付类任务中，知识库缺失时允许自动创建
- `3=ALWAYS`：尽量保持知识库结构完整（缺失则创建/补齐）

说明：
- 方案包（默认 `helloagents/plan_v2/`；兼容 `helloagents/plan/`）不受 `KB_CREATE_MODE` 影响：它是交付流程的核心产物。
- 若用户明确要求“不写任何文档/不创建 helloagents/”：必须先说明“知识库同步为交付必做项”；仅当用户二次确认仍要求跳过时才允许跳过，并在最终输出中标注风险。

## 上下文获取策略

1. 先读知识库核心文档（project/overview/arch）。
2. 按模块阅读 `helloagents/wiki/modules/<module>.md` 定位入口与真相源。
3. 需要“近期变更与回归证据”时优先查 `helloagents/wiki/memories/index.md` 与对应记忆体文档。
4. 信息不足再扫描代码库补齐。
5. 输出“来源说明”，区分文档结论与代码结论。

补充：知识库的“创建/读取/同步”统一约定见：`../references/services/knowledge.md`。

## 同步触发规则

- 代码改动后必须同步知识库。
- API 变更或对外契约变更必须同步更新 `helloagents/wiki/api.md` 与 `helloagents/CHANGELOG.md`。
- 若接口或页面行为涉及集合页展示字段/数据来源/权限可见/状态口径/动作承载方式，必须在 `helloagents/wiki/api.md` 或对应方案包 track 中保留可追溯入口。
- 数据模型变更更新 `helloagents/wiki/data.md`。
- 架构/模块边界变更更新 `helloagents/wiki/arch.md` 与 `helloagents/wiki/overview.md`。
- 模块行为变更更新 `helloagents/wiki/modules/<module>.md`。
- 若方案包命中 `document-link-matrix` 触发条件（以 `../SKILL.md` 的“条件增强轨道”章节为准），必须新建或更新 `tracks/implementation/document-link-matrix.md`。
- 若命中文档回链矩阵触发条件，或 `document-link-matrix.md` 已存在，则知识库同步时必须对照其“调整时必须同步 / 变更影响面表”核验 `helloagents/wiki/api.md`、`helloagents/wiki/data.md`、`helloagents/CHANGELOG.md` 是否漏更。
- 涉及方案 C 功能点闭环时，必须留下 `traceId` 或等价追溯 ID，并确保至少能从 `prd / fe-be-contract / test-cases / release-gate / evidence` 追到同一条功能点链路。
- 涉及方案 C 功能点闭环时，五字段的正式定义与收口位置统一以 `tracks/integration/fe-be-contract.md#功能点五字段闭环卡（强制）` 与 `../SKILL.md` 为准；知识库至少保留可追溯入口，缺失任一字段时不得宣称“闭环链路已冻结”。
- 涉及跨角色业务闭环时，必须至少留下“闭环矩阵”或其证据入口，确保能追到角色、入口、可见记录、动作、状态回显、通知回显。
- 若测试或验收依赖临时账号/密码/口令，必须留下可复现证据入口，至少包含账号、角色、口令来源、是否脱敏与复用方式。
- 若本轮命中 Release Gate 阻断、线上回退、用户拒收或高成本返工，必须沉淀 `Blameless Postmortem` 或等价无责复盘证据，并在 `helloagents/wiki/memories/index.md` 留入口。
- 可追溯回归：涉及关键业务/跨端契约的变更，推荐补充 `helloagents/wiki/memories/<module>/` 记忆体，并在 `helloagents/wiki/memories/index.md` 登记（便于检索与回归）。

## 测试凭据证据安全边界

- 允许落盘：账号标识、角色、凭据来源类型、获取/重置流程、脱敏策略、复用窗口、责任人。
- 禁止落盘：长期明文密码、API Key、数据库密码、会话 token、短信验证码、邮件验证码、重置链接原文。
- 若凭据属于一次性口令或临时重置结果，只允许记录“来源类型 + 再生流程 + 失效窗口”，不得在方案包、知识库或证据文件中明文保存口令本身。
- 若真相源中尚未冻结口令来源，只能记录为“待补”或“未确认”，不得用 `123456`、`admin123` 等占位值冒充真实凭据。
- 凭据值位若必须占位，只允许写 `[SOURCE_ONLY]`、`******` 或等价脱敏占位；出现可直接登录/调用的真实值，应视为阻断级文档风险。
- 若用户明确要求在本地调试阶段使用明文口令，仍不得写入长期知识库与方案包；最多允许保留在一次性、本地、可清理的临时运行环境中。

## 质量建议

- `helloagents/wiki/overview.md` 的“快速链接”建议至少包含：`helloagents/project.md`、`helloagents/wiki/arch.md`、`helloagents/wiki/api.md`、`helloagents/wiki/data.md`、`helloagents/wiki/memories/index.md`、`helloagents/plan_v2/`（或 `helloagents/plan/`，如项目仍保留 v1 兼容入口）、`helloagents/history/index.md`、`helloagents/CHANGELOG.md`。
- `helloagents/wiki/modules/` 文档以“入口定位 + 索引链接”为主：单页建议 **≤200 行**；超出则拆分主题页并在模块页保留索引入口。
- `helloagents/wiki/memories/index.md`：按条登记可追溯证据入口（脚本/接口请求/关键页面路径），避免只有结论没有复现与回归方式。
- 涉及集合页（表格/列表/卡片列表等）时，建议在知识库或方案包中保留“端别集合页展示契约/列表契约冻结表”的证据入口。
- 涉及跨角色闭环或测试账号时，建议在 `helloagents/wiki/memories/index.md` 或方案包中提供独立证据入口。
- 涉及方案 C 的闭环能力时，建议在知识库或方案包中保留“Pre-mortem / DoD / 追溯矩阵 / UAT / Release Gate / Postmortem”六步入口。

## 同步阻断项（强制）

- 命中文档回链矩阵触发条件的方案包，必须校验 `tracks/implementation/document-link-matrix.md` 是否存在且已接入 `outputs/how.md` / `tracks/implementation/write-packets.md`；若缺失，不得宣称“方案包与知识库同步完成”。
- 涉及集合页（表格/列表/卡片列表等）时，若缺少“端别集合页展示契约/列表契约冻结表”的证据入口，不得宣称该页面契约已稳定。
- 涉及跨角色闭环或测试账号时，若缺少独立证据入口，不得宣称回归证据完整。
- 涉及方案 C 的闭环能力时，若缺少六步入口或等价证据入口，不得宣称交付流程已完全抗西瓜化。

## 命令

- `~init`：初始化或重建。
- `~upgrade`：模板与结构升级。
- `~validate`：结构完整性与链接一致性检查。

## 脚本与降级（推荐）

> 脚本调用规范、ExecutionReport 与降级接手约定：见 `../references/rules/tools.md`。
> 无脚本环境（`SCRIPTS_ENABLED=false`）的手动 init/upgrade/validate：见 `../references/rules/noscript.md#9-手动知识库-initupgradevalidate`。

- `~init`（纯文件操作优先脚本）：`../scripts/upgradewiki.py --init`（必要时先 `--backup`）。
- `~upgrade`（纯文件操作优先脚本）：`../scripts/upgradewiki.py --scan/--backup` 获取现状与备份；涉及批量文件变更可用 `--write` 执行 JSON 计划。
- `~validate`：先用 `../scripts/upgradewiki.py --scan` 拿到文件清单，再做结构/链接/索引校验；方案包可用 `../scripts/validate_package.py` 一并校验。

## 输出要求

- 使用 `../helloagents-v8-templates/output-format.md`。
- 输出必须包含：知识库状态、变更文件、质量检查结果。
