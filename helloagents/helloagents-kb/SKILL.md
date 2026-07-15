---
name: helloagents-kb
description: HelloAgents v9 知识库（wiki/CHANGELOG/history）管理：初始化/补齐结构、备份、扫描与按计划写入（`upgradewiki.py`）。Use when 需要创建/维护 `helloagents/wiki/*`、`helloagents/CHANGELOG.md`、`helloagents/history/index.md` 等知识库文件，或为多会话/多人协作补齐可追溯入口。
---

# 知识库管理（KB，HelloAgents v9）

> 路径约定（强制）：本文示例中的 `<path-to-skill>` 固定指向主技能 `helloagents` 的根目录（包含 `scripts/`、`references/`、`vendor/`、`helloagents-templates/`），例如：`.../skills/helloagents`；不要指向当前子技能目录。

## 知识库结构（建议）

```text
helloagents/
├── CHANGELOG.md
├── project.md
├── wiki/
│   ├── overview.md
│   ├── arch.md
│   ├── api.md
│   ├── data.md
│   ├── memories/
│   │   ├── index.md
│   │   └── <module>/<id>_<slug>.md
│   └── modules/<module>.md
├── plan/YYYYMMDDHHMM_<feature>/
│   ├── manifest.md
│   ├── tracks/**
│   ├── outputs/{why,how,task}.md
│   └── ledgers/**
└── history/
    ├── index.md
    └── YYYY-MM/YYYYMMDDHHMM_<feature>/
```

> 说明：`plan_v2/` 仅作为历史兼容目录（如已存在可保留），v9 主链路使用 `plan/`。

## 核心原则

1. **SSOT 不变**：知识库是“索引与可追溯入口”，不替代方案包 SSOT（`tracks/product/*`、`tracks/data/*`）与执行台账（`ledgers/**/ledger.csv`）。
2. **最小必要**：只补齐缺失与需要同步的内容，避免无关重写。
3. **证据优先**：涉及接口/数据/权限/验收的变更，知识库至少要能回链到方案包或可复现证据入口。

## 脚本（纯文件操作）

> 说明：`upgradewiki.py` 只做目录/文件创建、扫描、备份与按计划写入；不会分析内容是否“写得对”。

- 扫描：`python "<path-to-skill>/scripts/upgradewiki.py" --scan --path "<project-root>"`
- 初始化/补齐最小结构与文件集：`python "<path-to-skill>/scripts/upgradewiki.py" --init --path "<project-root>"`
- 备份：`python "<path-to-skill>/scripts/upgradewiki.py" --backup --path "<project-root>"`
- 按 JSON 计划写入：`python "<path-to-skill>/scripts/upgradewiki.py" --write "<plan.json>" --path "<project-root>"`

## 模板来源

知识库模板真相源在：`<path-to-skill>/helloagents-templates/`（wiki/changelog/history/project）。

