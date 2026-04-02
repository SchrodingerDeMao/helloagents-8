#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从 CSV 单行生成 HelloAgents_v8 提交信息。"""

from __future__ import annotations

import argparse
import subprocess
import sys
from datetime import datetime
from pathlib import Path

sys.dont_write_bytecode = True

from csv_exec_common import issue_summary, load_issue, split_semicolon_like


def truncate(value: str, max_length: int) -> str:
    text = (value or "").replace("\r", " ").replace("\n", " ").strip()
    return text if len(text) <= max_length else text[: max_length - 1] + "…"


def staged_files(repo_root: Path) -> list[str]:
    result = subprocess.run(
        ["git", "diff", "--cached", "--name-status"],
        cwd=str(repo_root),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if result.returncode != 0:
        return []
    lines: list[str] = []
    for raw in result.stdout.splitlines():
        parts = raw.split("\t")
        if len(parts) >= 3 and parts[0].startswith("R"):
            lines.append(f"{parts[0]} {parts[1]} -> {parts[2]}")
        elif len(parts) >= 2:
            lines.append(f"{parts[0]} {parts[1]}")
    return lines


def bullets(items: list[str], limit: int) -> list[str]:
    return [f"- {item}" for item in items[:limit] if item]


def build_message(summary: dict[str, object], repo_root: Path, staged: bool) -> str:
    acceptance = split_semicolon_like(str(summary["acceptance_criteria"])) or split_semicolon_like(str(summary["description"]))
    refs = [str(item) for item in summary["refs"]]
    changed_files = staged_files(repo_root) if staged else []
    title = str(summary["title"] or "(no-title)")
    lines = [
        f"chore(csv-exec): close {summary['id']} {truncate(title, 72)}",
        "",
        f"Issue: {summary['id']}",
        f"Title: {title}",
        f"Source CSV: {summary['csv_path']}",
        f"Generated At: {datetime.now().astimezone().isoformat(timespec='seconds')}",
        "",
        "目标/验收：",
        *(bullets(acceptance, 8) or ["- （未提供 acceptance_criteria，请补齐）"]),
        "",
        "实现/变更：",
        "- 行为变化（请补齐，避免只写“改了文件”）：",
        "  - TODO: 用 3~7 条说明本次实现了什么能力/修复了什么问题/带来什么行为变化",
        "",
        "关键文件：",
    ]
    if changed_files:
        lines.extend(["- 变更文件（git staged）：", *[f"  - {item}" for item in changed_files[:30]]])
    else:
        lines.append("- 变更文件（git staged）：（未获取到 staged 变更；请先 git add 或取消 --staged）")
    lines.extend(
        [
            "- TODO: 从以上文件中挑出关键入口/核心文件（3~8 个），并说明它们对应的行为变化",
            "",
            "验证：",
            "- TODO: 写出你实际执行过的命令与结论；如受限写 validation_limited/manual_test/evidence/risk",
            "",
            "Refs：",
            *(bullets(refs, 20) or ["- TODO: 补至少 3 条 path:line 证据点"]),
            "",
        ]
    )
    for field, label in (
        ("review_initial_requirements", "Review（初审要求，来自台账）："),
        ("review_regression_requirements", "Review（回归要求，来自台账）："),
    ):
        items = split_semicolon_like(str(summary[field]))
        if items:
            lines.extend([label, *bullets(items, 10), ""])
    notes = [str(item) for item in summary["notes_tokens"]]
    if notes:
        lines.extend(["Notes（台账记录）：", *bullets(notes, 20), ""])
    lines.extend(["风险/待确认：", "- TODO: 真相源不足或外部依赖未验证的点必须写出来，阻止脑补", ""])
    return "\n".join(lines).rstrip() + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description="从 CSV 单行生成详细 commit message")
    parser.add_argument("--csv", required=True, help="issues/ 或 ledgers/ CSV 路径")
    parser.add_argument("--id", required=True, help="CSV issue id")
    parser.add_argument("--repo-root", default=".", help="仓库根目录")
    parser.add_argument("--staged", action="store_true", help="尝试读取 git staged 文件清单")
    parser.add_argument("--out", default="", help="输出文件路径；为空则打印到 stdout")
    args = parser.parse_args()

    ctx = load_issue(args.csv, args.id, args.repo_root)
    message = build_message(issue_summary(ctx), ctx.repo_root, args.staged)
    if args.out:
        out_path = Path(args.out)
        if not out_path.is_absolute():
            out_path = (ctx.repo_root / out_path).resolve()
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(message, encoding="utf-8")
        print(out_path.as_posix())
        return 0
    print(message, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
