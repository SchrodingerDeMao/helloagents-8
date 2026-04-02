# Ledger 执行模式（LEDGER_MASTER，预留）

## 当前状态

- `LEDGER_MASTER` 目前只定义术语与演进方向。
- `ledger` 相关完整语义（合法枚举、预留边界、是否可执行）统一以 `../state.md` 的“统一执行口径（SSOT）”章节为准。
- 本页只保留 ledger 专题视角的最小摘要：当前版本不提供真实 ledger 文件格式、真实写回脚本或自动派生视图；真正可执行的模式仍只有 `TASK_MASTER` 与 `CSV_MASTER`。

## 预期角色

- 当前状态主源将来可能升级为独立 ledger / status-ledger
- `outputs/task.md` 与 `issues/*.csv` 将成为 ledger 的派生视图
- 冲突检测、证据回链、release gate 回写将统一收口到 ledger

## 当前护栏

- 不要把 `LEDGER_MASTER` 当作已经实现的功能
- 当前若需要真实执行，请继续使用默认模式或 CSV 执行模式
- 所有文档/命令/验证都应明确：ledger 仅预留，不可伪放行
