#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
HelloAgents_v8 内置入口：将方案包导出为 issues CSV 快照

说明：
- 该脚本是 v8 的“内嵌入口”，默认调用同目录内置的 `helloagents_plan_to_issues_csv.mjs`。
- 目标：让用户只使用 HelloAgents_v8，也能直接完成 plan -> issues CSV 导出。

Usage:
    python export_plan_to_issues_csv.py [plan] [--path <repo-root>] [--dry-run]

Examples:
    python export_plan_to_issues_csv.py
    python export_plan_to_issues_csv.py helloagents/plan_v2/202601010930_demo
    python export_plan_to_issues_csv.py --path F:/gudingzichan-management --split-checkbox
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True

sys.path.insert(0, str(Path(__file__).parent))
from utils import ExecutionReport, script_error_handler, setup_encoding, validate_base_path


def _resolve_tool_script(explicit_script: str | None, repo_root: Path) -> Path:
    """
    解析导出脚本路径（默认 v8 内置脚本）。
    支持：
    1) 显式传入 --tool-script（仅限 HelloAgents_v8 包内维护用途）
    2) v8 同目录内置脚本（默认）
    """
    skill_root = Path(__file__).resolve().parents[1]
    if explicit_script:
        explicit_path = Path(explicit_script)
        resolved = explicit_path if explicit_path.is_absolute() else (Path(__file__).resolve().parent / explicit_path)
        if resolved.exists() and resolved.is_file():
            try:
                resolved.resolve().relative_to(skill_root)
            except ValueError as exc:
                raise ValueError(
                    f"--tool-script 仅允许指向 HelloAgents_v8 包内脚本，当前不接受外部路径: {resolved}"
                ) from exc
            return resolved.resolve()
        raise FileNotFoundError(f"--tool-script 指定脚本不存在: {resolved}")

    bundled_script = Path(__file__).resolve().parent / "helloagents_plan_to_issues_csv.mjs"
    if bundled_script.exists() and bundled_script.is_file():
        return bundled_script.resolve()

    raise FileNotFoundError(
        "未找到内置脚本 helloagents_plan_to_issues_csv.mjs，请检查 HelloAgents_v8 安装完整性。\n"
        f"期望路径：{bundled_script}\n"
        "如需临时覆盖可通过 --tool-script 显式指定。"
    )


def _build_command(args: argparse.Namespace, repo_root: Path, tool_script: Path, node_bin: str) -> list[str]:
    cmd = [node_bin, str(tool_script)]

    if args.plan:
        cmd.append(args.plan)

    cmd.extend(["--repo-root", str(repo_root)])

    if args.out:
        cmd.extend(["--out", args.out])
    if args.priority:
        cmd.extend(["--priority", args.priority])
    if args.prefix:
        cmd.extend(["--prefix", args.prefix])
    if args.area_config:
        cmd.extend(["--area-config", args.area_config])

    if args.init_area_config:
        cmd.append("--init-area-config")
    if args.print_area_config:
        cmd.append("--print-area-config")
    if args.no_area_autodiscover:
        cmd.append("--no-area-autodiscover")
    if args.force:
        cmd.append("--force")
    if args.split_checkbox:
        cmd.append("--split-checkbox")
    if args.dry_run:
        cmd.append("--dry-run")
    if args.formula_mode:
        cmd.extend(["--formula-mode", args.formula_mode])

    return cmd


def export_plan_to_issues_csv(args: argparse.Namespace) -> ExecutionReport:
    report = ExecutionReport("export_plan_to_issues_csv")
    repo_root = validate_base_path(args.path)
    report.set_context(repo_root=str(repo_root), plan=args.plan or "latest")

    tool_script = _resolve_tool_script(args.tool_script, repo_root)
    report.set_context(tool_script=str(tool_script))
    report.mark_completed("定位转换脚本", str(tool_script), "检查脚本路径存在且可读")

    node_bin = shutil.which(args.node_bin)
    if not node_bin:
        report.mark_failed(
            "检查 Node.js 环境",
            ["安装 Node.js（建议 >=18）", "重新运行导出命令"],
            f"未找到可执行文件: {args.node_bin}",
        )
        return report

    report.mark_completed("检查 Node.js 环境", node_bin, "执行 node -v 验证 Node.js 可用")

    cmd = _build_command(args, repo_root, tool_script, node_bin)
    report.set_context(command=cmd)

    try:
        completed = subprocess.run(
            cmd,
            cwd=str(repo_root),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
    except Exception as exc:
        report.mark_failed(
            "执行 plan->issues 导出",
            ["排查脚本参数/路径", "修复后重试"],
            str(exc),
        )
        return report

    summary = None
    if completed.stdout:
        for line in completed.stdout.splitlines():
            if line.startswith("HA_EXPORT_SUMMARY:"):
                raw = line[len("HA_EXPORT_SUMMARY:") :].strip()
                try:
                    summary = json.loads(raw)
                except Exception:
                    summary = None
        print(completed.stdout, end="" if completed.stdout.endswith("\n") else "\n")
    if completed.stderr:
        print(completed.stderr, file=sys.stderr, end="" if completed.stderr.endswith("\n") else "\n")

    report.set_context(returncode=completed.returncode)
    if completed.returncode != 0:
        report.mark_failed(
            "执行 plan->issues 导出",
            ["修复报错后重新导出"],
            "底层转换脚本执行失败（详见 stdout/stderr）",
        )
        return report

    if summary is not None:
        report.set_context(export_summary=summary)

    report.mark_completed(
        "执行 plan->issues 导出",
        "issues/*.csv",
        "检查 issues 目录新增或更新 CSV 快照",
    )
    report.mark_success("导出完成")
    return report


@script_error_handler
def main() -> None:
    setup_encoding()

    parser = argparse.ArgumentParser(description="HelloAgents_v8 内置入口：导出方案包为 issues CSV")
    parser.add_argument("plan", nargs="?", help="方案包目录或 task.md 路径（省略则使用最新方案包）")
    parser.add_argument("--path", default=None, help="项目根目录 (默认: 当前目录)")
    parser.add_argument("--out", default=None, help="输出 CSV 路径")
    parser.add_argument("--priority", default=None, help="默认优先级（例如 P1）")
    parser.add_argument("--prefix", default=None, help="自定义任务 ID 前缀")
    parser.add_argument("--area-config", default=None, help="area 配置 JSON 路径")
    parser.add_argument("--init-area-config", action="store_true", help="初始化 area 配置模板")
    parser.add_argument("--print-area-config", action="store_true", help="打印最终生效的 area 配置并退出")
    parser.add_argument("--no-area-autodiscover", action="store_true", help="关闭仓库自动探测")
    parser.add_argument("--force", action="store_true", help="配合 --init-area-config 覆盖已有配置")
    parser.add_argument("--split-checkbox", action="store_true", help="将 checkbox 拆分为多行 issues")
    parser.add_argument("--dry-run", action="store_true", help="仅预览，不写入文件")
    parser.add_argument(
        "--formula-mode",
        choices=["escape", "reject"],
        default="escape",
        help="CSV 公式注入防护策略：escape(默认) 或 reject(严格模式)",
    )
    parser.add_argument(
        "--tool-script",
        default=None,
        help="维护用途：显式指定 HelloAgents_v8 包内 helloagents_plan_to_issues_csv.mjs 路径",
    )
    parser.add_argument("--node-bin", default="node", help="Node 可执行文件名或路径")
    args = parser.parse_args()

    report = export_plan_to_issues_csv(args)
    report.print_report()
    raise SystemExit(0 if report.success else 1)


if __name__ == "__main__":
    main()
