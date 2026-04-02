---
name: helloagents-v8-codex-adapter
description: Codex CLI 宿主适配层：为 HelloAgents_v8（core）提供 Codex 环境的安装/升级/配置建议（.codex/config.toml、multi_agent roles、agents/*.toml）、以及与全局技能路由（如 gpt-cn-skill-router）的对接示例。Use when 你在 Codex CLI 中落地/升级 HelloAgents_v8，或需要把 core 与宿主策略解耦（core 不应强依赖路由/工具策略）。
---

# HelloAgents_v8 - Codex 宿主适配层（Adapter）

> 本技能只负责 **Codex 环境的适配**；`HelloAgents_v8` 本体视为 **core（产品）**。

## 1) 适配边界（强制）

- core（`HelloAgents_v8`）：方案包结构、tracks/outputs/脚本能力、门禁与口径（不应绑定某个路由器/某个宿主的固定开关名）。
- adapter（本技能）：Codex 专有的配置路径、multi_agent 开关、role 配置、以及“先路由再执行”的宿主协作示例。

## 2) Codex 配置要点（最小可执行）

1. 确保 core 技能可用：`helloagents-v8`（display_name 通常为 `HelloAgents_v8`）。
2. 若你希望“先技能路由再执行主流程”，在 Codex 的 `developer_instructions` 中放置宿主路由器（例如 `gpt-cn-skill-router`）：

```toml
# 示例：default 角色 developer_instructions（节选）
developer_instructions = """
先执行全局技能路由：`gpt-cn-skill-router`
再读取并使用主流程技能：`helloagents-v8`
"""
```

3. 若要启用多代理并行，确保你的 Codex 配置中已开启 `multi_agent` 且 roles 已配置；参考本技能提供的示例文件：
   - `C:/Users/Administrator/.codex/skills/helloagents-v8-codex-adapter/examples/user-config.toml.helloagents_v8.template.toml`
   - `C:/Users/Administrator/.codex/skills/helloagents-v8-codex-adapter/examples/codex-config-multi-agent.example.toml`
   - `C:/Users/Administrator/.codex/skills/helloagents-v8-codex-adapter/examples/agents/*.toml`
   - `C:/Users/Administrator/.codex/skills/helloagents-v8-codex-adapter/examples/quick-flow-example.md`
4. 兼容新版 Codex 子代理文件要求：`examples/agents/*.toml` 需包含 `name`、`description`、`developer_instructions` 三个必填项。本技能模板已补齐，拷贝到 `~/.codex/agents` 后可直接使用。

## 3) 安装/升级（可选）

本技能内置面向 Codex 的安装脚本（adapter）：  
- `C:/Users/Administrator/.codex/skills/helloagents-v8-codex-adapter/scripts/install_helloagents_v8.py`
- `C:/Users/Administrator/.codex/skills/helloagents-v8-codex-adapter/scripts/install_helloagents_v8.ps1`
- `C:/Users/Administrator/.codex/skills/helloagents-v8-codex-adapter/scripts/install_helloagents_v8.cmd`

建议先查看帮助，再按需执行：

```powershell
python -X utf8 C:/Users/Administrator/.codex/skills/helloagents-v8-codex-adapter/scripts/install_helloagents_v8.py --help
```

## 4) 验证（推荐）

```powershell
python -X utf8 C:/Users/Administrator/.codex/skills/helloagents-v8/scripts/validate_package.py --path C:/Users/Administrator/.codex/skills/helloagents-v8/examples/status-sync-fixture-workspace 202603161108_demo-status-sync
```
