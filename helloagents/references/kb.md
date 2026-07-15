# 知识库（KB）入口（HelloAgents v9，可选）

> 定位：知识库是“索引与可追溯入口层”，不替代 v9 的方案包（`helloagents/plan/**`）与执行台账（`ledgers/**/ledger.csv`）。
> 模板位于本技能目录：`helloagents-templates/`（只做“最小结构/索引入口”，不参与 v9 主链路门禁）。

## 1) 你什么时候需要 KB

- 你希望在项目里保留：`wiki/` 总览、架构、API、数据、模块索引，以及 `CHANGELOG.md`、`history/index.md` 作为长期可检索入口。
- 你希望多会话/多人协作时，有一个“能回链到方案包/证据”的稳定索引层。

## 2) 脚本入口（纯文件操作）

> 脚本：`scripts/upgradewiki.py`  
> 说明：只做目录/文件创建、扫描、备份与按计划写入；**不会**判断文档内容是否正确。

- 扫描当前 KB：`python "<path-to-skill>/scripts/upgradewiki.py" --scan --path "<project-root>"`
- 初始化/补齐最小结构与文件集：`python "<path-to-skill>/scripts/upgradewiki.py" --init --path "<project-root>"`
- 备份：`python "<path-to-skill>/scripts/upgradewiki.py" --backup --path "<project-root>"`
- 按 JSON 计划写入：`python "<path-to-skill>/scripts/upgradewiki.py" --write "<plan.json>" --path "<project-root>"`

## 3) 模板真相源

- 目录：`helloagents-templates/`
- 关键模板：
  - `project-template.md`
  - `changelog-template.md`
  - `history-index-template.md`
  - `wiki-*.md`

## 4) 建议用法（最小闭环）

1. 在目标项目先创建方案包：`python "<path-to-skill>/scripts/create_package.py" <feature> --path "<project-root>"`
2. 初始化 KB：`python "<path-to-skill>/scripts/upgradewiki.py" --init --path "<project-root>"`
3. 开始填写/同步 wiki 内容（由人或 AI 依据真相源完成，不由脚本自动生成）。

