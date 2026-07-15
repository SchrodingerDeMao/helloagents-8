---
name: helloagents-codex-adapter
description: Codex CLI 宿主适配层：为 HelloAgents v9（core）提供 Codex 配置/路由/协作建议；并提供 2~3 个“只读检索子代理（前端/后端/文档）”的最小配置示例与安装脚本，用于加速证据收敛与需求澄清（不参与写入）。Use when 你要在 Codex CLI 中落地/升级 HelloAgents v9，或希望在 v9 的 ledger 并行体系外，引入受控的只读子代理来提速检索与需求收集。
---

# HelloAgents v9 - Codex 宿主适配层（Adapter）

> 本技能只负责 **Codex 环境的适配**；`helloagents`（v9）本体视为 **core（产品）**。
> 路径约定（强制）：本文示例中的 `<path-to-skill>` 固定指向主技能 `helloagents` 的根目录（包含 `scripts/`、`references/`、`vendor/`、`helloagents-templates/`），例如：`.../skills/helloagents`；不要指向当前子技能目录。

## 1) 适配边界（强制）

- core（`helloagents`）：方案包结构、tracks/outputs/ledgers、脚本能力、门禁与口径（不应强依赖某个宿主路由器/开关名）。
- adapter（本技能）：Codex 专有的配置路径、技能路由接入方式、以及“多会话 ledger 并行”的协作建议；并提供 2~3 个**受控只读**的检索子代理模板（可选）。

## 2) Codex 配置建议（最小可执行）

1. 建议在 Codex 的 `developer_instructions` 中先启用全局技能路由器（例如 `gpt-cn-skill-router`），再使用主技能 `helloagents`：

```toml
developer_instructions = """
先执行全局技能路由：`gpt-cn-skill-router`
再根据请求命中并使用 HelloAgents v9：`helloagents`

【强制】HelloAgents v9（Codex）主代理约定：
- v9 的正式并行执行=多会话 + ledger/write_scope（v9 core 不 spawn 子代理写入）。
- 本机 `multi_agent` 仅用于 2~3 个只读检索子代理（证据锚点 + 需求澄清，不产出补丁）。
- GitNexus 为代码索引与语义分析唯一主路径；主代理与只读子代理统一使用 GitNexus MCP（`query/context/impact`）。
- 前端/后端只读子代理使用 GitNexus + `rg` + Desktop Commander 收敛证据；docs 子代理以 `rg` + Desktop Commander 为主并可按需使用 GitNexus（必要时向主代理请求代查）。
"""
```

完整可复制版本见：`<path-to-skill>/helloagents-codex-adapter/examples/developer-instructions-helloagents-v9-main.example.toml`

2. v9 的并行策略默认是 **多会话 + 单台账认领**，不依赖 `multi_agent` spawn 子代理并行。

## 3) （可选）只读检索子代理（2~3 个）：`ha_v9_research_frontend` / `ha_v9_research_backend` / `ha_v9_research_docs`

当你希望“提升证据检索/需求澄清的速度”，但又不想让子代理写入（避免与 v9 的 ledger/write_scope 并行模型冲突）时，可以配置 2~3 个只读子代理（前端/后端/文档分片）：

- 角色名（推荐 2~3 个）：
  - `ha_v9_research_frontend`：前端证据锚点/引用分布/交互口径收敛
  - `ha_v9_research_backend`：后端证据锚点/接口口径/配置来源收敛
  - `ha_v9_research_docs`：文档/契约/知识库线索收敛（用于“从文档反推缺口与澄清问题”，不改口径）
- 角色定位（共性）：证据锚点 + 需求澄清问题收敛（只读，不产出补丁）
- 工具策略（建议）：主代理与只读子代理统一使用 GitNexus MCP + `rg` + Desktop Commander（避免每个子线程重复初始化其他索引路径）。
- 角色配置文件模板：
  - `<path-to-skill>/helloagents-codex-adapter/examples/agents/ha-v9-research-frontend.toml`
  - `<path-to-skill>/helloagents-codex-adapter/examples/agents/ha-v9-research-backend.toml`
  - `<path-to-skill>/helloagents-codex-adapter/examples/agents/ha-v9-research-docs.toml`
- 兼容新版 Codex 子代理文件要求：上述 `<path-to-skill>/helloagents-codex-adapter/examples/agents/*.toml` 已补齐 `name`、`description`、`developer_instructions` 三个必填项，安装后可直接被 Codex 识别。
- 参考 config.toml 片段：`<path-to-skill>/helloagents-codex-adapter/examples/codex-config-helloagents-v9-research.example.toml`

### 一键安装（推荐）

> 安装脚本会：同步 v9 core 技能到 `<CODEX_HOME>/skills/helloagents/`；同步只读子代理到 `<CODEX_HOME>/agents/helloagents_v9/`；并在 `<CODEX_HOME>/config.toml` 中插入一个带 marker 的 `[agents.ha_v9_research_*]` 区块（避免重复声明）。

（Windows 推荐）直接运行 `<path-to-skill>/helloagents-codex-adapter/scripts/install_helloagents_v9.cmd`（不带参数）会进入交互式菜单（`--wizard`）。
（可选）你也可以运行 `<path-to-skill>/helloagents-codex-adapter/scripts/install_helloagents_v9.ps1`；脚本已内置 UTF-8 输出设置，但仍建议优先使用 `.cmd` wrapper（口径更一致）。

```powershell
python -X utf8 "<path-to-skill>/helloagents-codex-adapter/scripts/install_helloagents_v9.py" --help
# 示例：统一设置只读子代理思考强度，并单独压低 docs 角色
python -X utf8 "<path-to-skill>/helloagents-codex-adapter/scripts/install_helloagents_v9.py" --sub-agent-reasoning-effort high --role-reasoning-effort docs=low
# 若你在 Codex CLI 内运行安装脚本，Windows 可能因文件占用报 WinError 32（无法覆盖 skills/helloagents）。
# 可先用 --no-skill-sync 仅更新 config/agents，关闭 Codex 后再重试完整安装：
python -X utf8 "<path-to-skill>/helloagents-codex-adapter/scripts/install_helloagents_v9.py" --no-skill-sync
```

## 4) 核心脚本入口（core）

- 建包：`python "<path-to-skill>/scripts/create_package.py" <feature> --path "<project-root>"`
- 校验：`python "<path-to-skill>/scripts/validate_package.py" <package> --path "<project-root>"`
- 刷新总览：`python "<path-to-skill>/scripts/harden_package.py" <package> --path "<project-root>"`

## 5) 验证（推荐）

```powershell
python -X utf8 "<path-to-skill>/scripts/check_bindings.py" --all-modes
```
