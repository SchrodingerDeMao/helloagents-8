# 回归自动化样例（维护用途，HelloAgents v9）

> 本文档只服务于 `helloagents`（v9）维护/发版前回归，不属于日常主路径。  
> 目标：把关键脚本链路跑一遍，尽早发现 `references/skill-bindings.toml` 的回归。

## 1. 适用前提

- Python 3.11+ 可用（脚本依赖标准库 `tomllib`）
- 能运行：`python -X utf8`
- 本技能目录可访问（示例：`<CODEX_HOME>/skills/helloagents` 或本仓库内 `.../skills/helloagents`）

## 2. 本机最小回归（推荐）

```bash
python -X utf8 "<path-to-skill>/scripts/run_regression_chain.py" --cleanup
```

说明：

- 默认会创建临时工作区；失败时保留工作区用于排查。
- 输出为 JSON：包含每一步命令、stdout/stderr、返回码与工作区路径。
- 链路会冒烟执行 `upgradewiki.py --init/--scan`（知识库 wiki 模板与 KB 流程）。

## 3. 失败排查建议

1) 先看 JSON 里的 `error` 与最后一个失败步骤的 `stderr`  
2) 进入 `workspace_root` 查看生成的方案包与文件结构  
3) 单步重放（把 JSON 里该 step 的 command 拷贝出来重跑）

## 4. GitHub Actions（self-hosted Windows runner 示例）

示例文件：`examples/regression-automation/github-actions-self-hosted-windows.example.yml`

使用方式：

- 复制到目标仓库：`.github/workflows/helloagents-v9-regression-chain.yml`
- 按 runner 实际安装位置修改 `HELLOAGENTS_V9_ROOT`

## 5. Windows 计划任务（最小示例）

示例文件：`examples/regression-automation/run-regression-chain-scheduled.example.cmd`

特点：

- 回归 JSON 与 stderr 会落到 `logs/`，便于事后追溯
- 成功后自动清理临时 workspace（可按需关闭）
