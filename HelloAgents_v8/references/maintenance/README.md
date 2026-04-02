## Maintenance 入口

> 这组文档是 `HelloAgents_v8` 的维护者资料，不属于日常使用主路径。
> 目标：把“升级蓝图 / 升级拆单 / 剩余 backlog”收纳到 `references/maintenance/`，避免干扰主路径说明文档。

## 包含内容

- `progressive-disclosure-upgrade.md`
  - 作用：记录“渐进式披露 + 单接口单任务 + 字段冻结 + 双模式 CSV 导出”的升级蓝图。
  - 当前定位：设计蓝图 + 已落地行为对照。

- `progressive-disclosure-work-items.md`
  - 作用：记录升级拆单、当前完成度与剩余 backlog。
  - 当前定位：维护台账；供后续继续改造 `migrate_package.py`、细化缺口分桶、补更多导出控制项时参考。

- `../../scripts/run_regression_chain.py`
  - 作用：在临时或指定空工作区中串行执行 `create_package -> harden_package -> export_plan_to_issues_csv -> sync_task_and_csv_status -> validate_package` 的整链回归。
  - 当前定位：维护/发版前回归脚本；默认先做双向 dry-run，再做真实写回校验，最后输出 JSON 摘要。

- `../../scripts/run_regression_chain.cmd`
  - 作用：Windows 入口包装，便于双击或命令行直接触发 Python 回归脚本。
  - 当前定位：仅供维护者使用；实际逻辑仍以 `run_regression_chain.py` 为准。

## 何时打开

- 你在维护 `HelloAgents_v8` 技能本身。
- 你要回答“这套能力为什么这么设计”。
- 你要判断“哪些升级已经做完，哪些还没做”。
- 你要继续推进技能脚本和模板改造，而不是单纯使用技能。

## 何时不要优先打开

- 只是正常使用 `HelloAgents_v8` 跑 `evaluate / analyze / design / develop`。
- 只是阅读主流程、阶段、门禁、命令说明。

这类场景优先看：
- `../index.md`
- `../../SKILL.md`
- `../package.md`
- `../multi_agent.md`
- `../collaboration-blueprint.md`
