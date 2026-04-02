# 知识库服务（HelloAgents_v8）

> 目的：统一知识库（`helloagents/`）的创建/读取/同步约定，确保“文档反映代码真实状态”。

## 1. SSOT 结构（摘要）

详细结构以 `../../helloagents-v8-kb/SKILL.md` 为准；典型形态：

```text
helloagents/
├── CHANGELOG.md
├── project.md
├── wiki/overview.md
├── wiki/{arch,api,data}.md
├── wiki/modules/<module>.md
├── wiki/memories/index.md
├── plan_v2/YYYYMMDDHHMM_<feature>/{manifest.md,tracks/**,outputs/**}
├── plan/YYYYMMDDHHMM_<feature>/{why,how,task}.md（v1 兼容，只用于兼容读取 / 迁移）
└── history/index.md
```

## 2. 上下文获取策略（推荐顺序）

1. 若知识库已存在：优先读 `project.md`、`wiki/overview.md`、相关 `wiki/modules/*.md`。
2. 若知识库缺失或信息不足：再扫描代码库补齐（避免一次性读取过多无关文件）。

## 3. 同步原则（必须）

- **代码是执行事实来源，不改变全局优先级**：全局仍遵循“用户指令 > 现有文档/契约 > 代码与测试 > 通用经验”；仅当文档与代码不一致，且本次任务目标不是修复代码时，才默认更新文档以匹配代码现状。
- **最小必要更新**：只更新与本次变更相关的模块/接口/数据/流程。

## 4. 同步触发与落点（最小）

- **模块行为变更**：更新 `wiki/modules/<module>.md`（入口定位 + 真相源索引 + 回归入口）。
- **接口变更 / 对外契约变更**：同步到 `wiki/api.md` 与 `CHANGELOG.md`（索引为主，避免复制大段实现）。
- **数据/DDL 变更**：同步到 `wiki/data.md`。
- **跨模块/重要变更**：建议补一条记忆体 `wiki/memories/<module>/<id>_<slug>.md`，并登记到 `wiki/memories/index.md`。
- **阻断 / 回退 / 拒收 / 高成本返工**：必须补一条记忆体并登记到 `wiki/memories/index.md`。
- **每次交付**：按 `../../helloagents-v8-templates/changelog-template.md` 更新 `CHANGELOG.md`，并确保 `history/index.md` 有可追溯索引。

## 5. 开关与边界

- `KB_CREATE_MODE`：是否自动创建/补齐知识库结构，详见 `../../helloagents-v8-kb/SKILL.md` 与 `../state.md`。
- 若用户明确要求“不写任何文档/不创建 helloagents/”：必须先说明“知识库同步为交付必做项”；仅当用户二次确认仍要求跳过时才允许跳过，并在最终输出中标注风险。
