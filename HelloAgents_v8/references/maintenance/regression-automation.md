# 回归自动化样例（维护用途）

> 本文档只服务于 `HelloAgents_v8` 维护/发版前回归，不属于日常主路径。
> 目标：把 `run_regression_chain.py` 的自动触发样例固定下来，避免每次临时拼命令。

## 1. 适用前提

- 已安装 `HelloAgents_v8`，并确认脚本存在：`<HELLOAGENTS_V8_ROOT>/scripts/run_regression_chain.py`（示例：`C:/Users/Administrator/.codex/skills/HelloAgents_v8/scripts/run_regression_chain.py`）
- Python 3 可执行，并支持 `python -X utf8`
- 若走 GitHub Actions，推荐 **self-hosted Windows runner**；示例默认不假设 GitHub Hosted Runner 预装该技能目录

## 2. GitHub Actions（最小示例）

示例文件：`../../examples/regression-automation/github-actions-self-hosted-windows.example.yml`

使用方式：
- 复制到目标仓库：`.github/workflows/helloagents-v8-regression-chain.yml`
- 根据 runner 实际安装位置调整 `HELLOAGENTS_V8_ROOT`
- 若只想手动触发，可删除 `schedule`

特点：
- 每次运行使用独立临时工作区，避免污染 runner
- 运行后自动 `--cleanup`
- JSON 摘要会作为 artifact 上传，便于排查失败链路

## 3. Windows 计划任务（最小示例）

示例文件：`../../examples/regression-automation/run-regression-chain-scheduled.example.cmd`

使用方式：
- 复制到一个稳定目录，例如：`C:\ops\helloagents-v8\run-regression-chain-scheduled.cmd`
- 根据本机实际情况调整 `HELLOAGENTS_V8_ROOT` 与 `LOG_DIR`
- 用任务计划程序或 `schtasks` 注册

示例注册命令：

```cmd
schtasks /Create /TN "HelloAgents_v8 Regression Chain" /SC DAILY /ST 21:30 /RL HIGHEST /TR "C:\ops\helloagents-v8\run-regression-chain-scheduled.cmd"
```

产物说明：
- 标准输出 JSON 会落到 `%LOG_DIR%\run_regression_chain_<timestamp>.json`
- 标准错误会落到 `%LOG_DIR%\run_regression_chain_<timestamp>.stderr.log`
- 工作区在执行后自动清理

## 4. 建议口径

- 自动化回归只用于验证脚本链路是否可用，不等同于方案包已进入 `final_gate=true`
- 若回归失败，优先保留 JSON 回执与 stderr 日志，再定位具体失败脚本
- 若要扩成正式 CI 门禁，建议后续追加：失败通知、日志归档周期、历史报告清理策略
