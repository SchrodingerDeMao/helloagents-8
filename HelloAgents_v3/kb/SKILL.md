---
name: kb
description: 知识库管理规则；用于初始化、同步、审计与上下文读取，确保知识库与代码一致。
---

# 知识库管理（KB）

## 知识库结构

```text
helloagents/
├── CHANGELOG.md
├── project.md
├── wiki/
│   ├── overview.md
│   ├── arch.md
│   ├── api.md
│   ├── data.md
│   └── modules/<module>.md
├── plan/YYYYMMDDHHMM_<feature>/
│   ├── why.md
│   ├── how.md
│   └── task.md
└── history/
    ├── index.md
    └── YYYY-MM/YYYYMMDDHHMM_<feature>/
```

## 核心原则

1. 代码是执行事实真相源。
2. 文档必须反映代码真实状态。
3. 只做最小必要更新，避免无关重写。

## 上下文获取策略

1. 先读知识库核心文档（project/overview/arch）。
2. 信息不足再扫描代码库补齐。
3. 输出“来源说明”，区分文档结论与代码结论。

## 同步触发规则

- 代码改动后必须同步知识库。
- API变更更新 `wiki/api.md`。
- 数据模型变更更新 `wiki/data.md`。
- 架构/模块边界变更更新 `wiki/arch.md` 与 `wiki/overview.md`。
- 模块行为变更更新 `wiki/modules/<module>.md`。

## 命令

- `~init`：初始化或重建。
- `~upgrade`：模板与结构升级。
- `~validate`：结构完整性与链接一致性检查。

## 输出要求

- 使用 `templates/output-format.md`。
- 输出必须包含：知识库状态、变更文件、质量检查结果。
