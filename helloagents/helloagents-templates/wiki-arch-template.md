# 架构设计

## 总体架构
```mermaid
flowchart TD
    A[组件A] --> B[组件B]
```

## 技术栈
- **后端:** [语言/框架]
- **前端:** [框架/库]
- **数据:** [数据库/存储]

## 核心流程
```mermaid
sequenceDiagram
    Participant->>System: Action
```

## 重大架构决策

完整的 ADR / Decision IDs 默认存储在承载决策的方案包 `helloagents/plan/*/tracks/*`（或历史归档 `helloagents/history/*/*/tracks/*`）中；本章节只维护索引入口，避免重复维护。

| adr_id | title | date | status | affected_modules | details |
|--------|-------|------|--------|------------------|---------|
| ADR-[编号] | [标题] | YYYY-MM-DD | ✅已采纳/❌已废弃 | [模块列表] | [链接] |

