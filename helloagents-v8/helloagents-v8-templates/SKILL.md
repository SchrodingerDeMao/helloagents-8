---
name: helloagents-v8-templates
description: 模板与输出格式集合：为 Wiki、方案包、tracks、outputs 提供可复用模板导航。Use when 需要精确选择某一类文档模板、统一输出格式，或确认某个模板文件应该落到哪里；不要在已经明确模板路径时重复加载整套模板说明。
---

# 文档模板集合（HelloAgents_v8）

> 本 SKILL 只负责“模板导航 + 选择建议”。模板真相源在当前目录（如 `./planv2-*.md`、`./wiki-*.md`）下的具体文件中。
> 若本文与模板文件内容不一致，以模板文件为准。

## 何时使用

- 需要为 Wiki、方案包、tracks、outputs 选择正确模板。
- 需要确认某个模板文件的典型落点。
- 需要统一当前回答或文档输出格式。

## 何时不使用

- 已明确知道目标模板文件路径，且只需要直接读取该模板内容。
- 只需要修改模板实例文件，而不是选择模板。
- 任务重点是知识库同步、方案设计或代码实现，而不是模板导航。

## 使用原则（必须）

1. 将模板中的 `[...]` / `{...}` 占位符替换为实际内容。
2. **语言规范**：除代码标识符/命令/日志外，默认使用中文；必要时保留英文技术术语。
3. **最小必要**：只读取并填充你当前要用的模板文件，避免把所有模板一次性加载进上下文。
4. **真相源优先**：模板文件为真相源；脚本/文档若引用模板，以模板文件为准。

更完整的“模板落地/存在性检查/脚本降级”规则见：`../references/services/templates.md`。

## 输入

- 当前要产出的文档类型或输出类型。
- 若已知目标目录，也作为模板选择输入。
- 若只需要一种模板，默认只读取一种，不扩读整套模板目录。

## 场景 → 模板选择

- **输出格式（SSOT）**：`output-format.md`
- **方案包（默认 v2）**：`planv2-manifest-template.md`、`planv2-output-why-template.md`、`planv2-output-how-template.md`、`planv2-output-task-template.md`、`planv2-track-*.md`
- **方案包（v2 条件增强轨道）**：`planv2-track-implementation-document-link-matrix-template.md`（用于新增真相源的回链矩阵 / 依赖图 / 影响面表）
- **方案包（v1 兼容，仅历史迁移/读取）**：`plan-why-template.md`、`plan-how-template.md`、`plan-task-template.md`
- **变更记录（Changelog）**：`changelog-template.md`
- **变更历史索引（history/index.md）**：`history-index-template.md`
- **知识库（wiki）**：
  - 总览：`wiki-overview-template.md`
  - 架构：`wiki-arch-template.md`
  - API：`wiki-api-template.md`
  - 数据模型：`wiki-data-template.md`
  - 模块页：`wiki-module-template.md`
  - 记忆体单页：`wiki-memory-template.md`
  - 记忆体索引：`wiki-memories-index-template.md`
- **项目技术约定（project.md）**：`project-template.md`
- **版本号定位参考（可选）**：`version-source-map.md`

## 模板清单（按典型落点）

> 说明：落点以 `helloagents/` 知识库结构为参考；具体以项目实际结构与脚本约定为准。

### 1. 对话输出 SSOT（不落盘）

- `output-format.md`：阶段输出/等待确认/取消/错误的统一格式。

### 2. 方案包（默认 `plan_v2/`，兼容 `plan/`；新建方案包不建议继续使用 `plan/`）

- `planv2-manifest-template.md` → `helloagents/plan_v2/YYYYMMDDHHMM_<feature>/manifest.md`
- `planv2-track-*.md` / `planv2-track-*.mmd` → `helloagents/plan_v2/YYYYMMDDHHMM_<feature>/tracks/**`
- `planv2-output-why-template.md` → `helloagents/plan_v2/YYYYMMDDHHMM_<feature>/outputs/why.md`
- `planv2-output-how-template.md` → `helloagents/plan_v2/YYYYMMDDHHMM_<feature>/outputs/how.md`
- `planv2-output-task-template.md` → `helloagents/plan_v2/YYYYMMDDHHMM_<feature>/outputs/task.md`
- `planv2-track-implementation-document-link-matrix-template.md` → `helloagents/plan_v2/YYYYMMDDHHMM_<feature>/tracks/implementation/document-link-matrix.md`（是否命中触发条件以 `../SKILL.md` 的“条件增强轨道”章节为准）
- `plan-why-template.md` → `helloagents/plan/YYYYMMDDHHMM_<feature>/why.md`（v1 兼容）
- `plan-how-template.md` → `helloagents/plan/YYYYMMDDHHMM_<feature>/how.md`（v1 兼容）
- `plan-task-template.md` → `helloagents/plan/YYYYMMDDHHMM_<feature>/task.md`（v1 兼容）

### 3. 变更记录与索引

- `changelog-template.md` → `helloagents/CHANGELOG.md`
- `history-index-template.md` → `helloagents/history/index.md`

### 4. 知识库（wiki/）

- `project-template.md` → `helloagents/project.md`
- `wiki-overview-template.md` → `helloagents/wiki/overview.md`
- `wiki-arch-template.md` → `helloagents/wiki/arch.md`
- `wiki-api-template.md` → `helloagents/wiki/api.md`
- `wiki-data-template.md` → `helloagents/wiki/data.md`
- `wiki-module-template.md` → `helloagents/wiki/modules/<module>.md`
- `wiki-memories-index-template.md` → `helloagents/wiki/memories/index.md`
- `wiki-memory-template.md` → `helloagents/wiki/memories/<module>/<id>_<slug>.md`（或 `<id>.md`，以项目约定为准）

### 5. 参考材料（按需）

- `version-source-map.md`：用于定位“版本号从哪里读/怎么递增”，常用于更新 `CHANGELOG.md`。

## 工作流

1. 先根据任务识别当前只需要哪一类模板。
2. 只读取该模板文件，不整包展开所有模板。
3. 按模板落点写入目标文件，并替换占位符。
4. 若模板实例与模板说明冲突，以模板文件本身为准。
5. 写入后，补齐必要的交叉链接（如 `history/index.md` 指向归档、`CHANGELOG.md` 指向方案包/记忆体）。
6. 若涉及接口契约变化（路径/入参/返回/权限/业务语义），同步更新 `helloagents/wiki/api.md` 与 `helloagents/CHANGELOG.md`。
7. 若命中门禁阻断 / 线上回退 / 用户拒收 / 重大返工，补 `wiki-memory-template.md` 与 `wiki-memories-index-template.md`，为 `release-gate` / `CHANGELOG.md` 提供可追溯入口。
8. 若当前是新增真相源 / DB 实物入口 / 执行入口文档的方案包，优先考虑是否需要 `planv2-track-implementation-document-link-matrix-template.md`，不要等到 develop 阶段再补回链关系。

## 验证方式

- 检查所选模板是否与当前任务类型匹配。
- 检查输出是否仍保留未替换占位符。
- 检查最终写入路径是否与模板说明的典型落点一致。

## 安全与边界

- 本技能只做模板导航，不替代 `design`、`kb`、`develop` 等主流程技能。
- 不要因为模板目录存在，就把所有模板一次性读入上下文。
- 若模板文件与说明文案冲突，以模板文件为唯一真相源。

## 参考入口

- 模板服务规则：`../references/services/templates.md`
- 主流程总览：`../SKILL.md`
- 设计阶段：`../helloagents-v8-design/SKILL.md`
- 知识库阶段：`../helloagents-v8-kb/SKILL.md`
- 输出格式模板：`output-format.md`
