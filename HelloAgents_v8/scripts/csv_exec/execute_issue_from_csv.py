#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""HelloAgents_v8 CSV 执行模式单条 issue 协调入口。"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True

from csv_exec_common import append_note, issue_summary, load_issue, markdown_list, update_state_field, write_issue


def parse_setters(items: list[str]) -> list[tuple[str, str]]:
    pairs: list[tuple[str, str]] = []
    for item in items:
        if "=" not in item:
            raise SystemExit(f"--set 需要使用 field=value 形式：{item}")
        field, value = item.split("=", 1)
        pairs.append((field.strip(), value.strip()))
    return pairs


def render_markdown(summary: dict[str, object], row_changes: list[str], extras: list[str]) -> str:
    lines = [
        f"# CSV 执行简报：{summary['id']} {summary['title'] or '(no-title)'}",
        "",
        "## 当前状态",
        "",
        *markdown_list([f"{key}={value}" for key, value in summary["states"].items()], "（空）"),
        "",
        "## 执行边界",
        "",
        f"- CSV: `{summary['csv_path']}`",
        f"- area: {summary['area'] or '未标注'}",
        f"- phase: {summary['phase'] or '未标注'}",
        f"- task_node_id: `{summary['task_node_id'] or '未绑定'}`",
        f"- traceId: `{summary['traceId'] or '未绑定'}`",
        f"- interface_id: `{summary['interface_id'] or '未绑定'}`",
        "",
        "## 描述",
        "",
        f"- {summary['description'] or '（空）'}",
        "",
        "## 验收口径",
        "",
        *markdown_list([str(item) for item in str(summary['acceptance_criteria']).split('；') if item], "（空）"),
        "",
        "## Refs",
        "",
        *markdown_list([str(item) for item in summary["refs"]], "（空）"),
        "",
        "## 本次计划变更",
        "",
        *markdown_list(row_changes, "（无 CSV 行更新）"),
        "",
        "## 后续建议命令",
        "",
        *markdown_list(extras, "（无）"),
        "",
    ]
    return "\n".join(lines)


def run_python(script: Path, args: list[str], cwd: Path) -> tuple[int, str]:
    result = subprocess.run(
        [sys.executable, "-B", str(script), *args],
        cwd=str(cwd),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if result.stdout:
        print(result.stdout, end="" if result.stdout.endswith("\n") else "\n")
    if result.stderr:
        print(result.stderr, file=sys.stderr, end="" if result.stderr.endswith("\n") else "\n")
    return result.returncode, result.stdout.strip()


def main() -> int:
    parser = argparse.ArgumentParser(description="单条 CSV issue 执行协调入口")
    parser.add_argument("--csv", required=True, help="issues/ 或 ledgers/ CSV 路径")
    parser.add_argument("--id", required=True, help="CSV issue id")
    parser.add_argument("--repo-root", default=".", help="仓库根目录")
    parser.add_argument("--set", action="append", default=[], help="更新状态字段：field=value，可重复")
    parser.add_argument("--append-note", action="append", default=[], help="向 notes 追加 token，可重复")
    parser.add_argument("--write-csv", action="store_true", help="真实写回 CSV")
    parser.add_argument("--summary-out", default="", help="把执行简报写入文件")
    parser.add_argument("--summary-format", choices=["markdown", "json"], default="markdown")
    parser.add_argument("--generate-memory", action="store_true", help="生成 memories 文档")
    parser.add_argument("--update-memory-index", action="store_true", help="同时更新 memories 索引")
    parser.add_argument("--memory-out-dir", default="helloagents/wiki/memories", help="memories 输出目录")
    parser.add_argument("--memory-index-file", default="helloagents/wiki/memories/index.md", help="memories 索引路径")
    parser.add_argument("--generate-commit-message", action="store_true", help="生成 commit message")
    parser.add_argument("--commit-out", default=".git/commit-msg.txt", help="commit message 输出路径")
    parser.add_argument("--staged", action="store_true", help="生成 commit message 时读取 staged 文件")
    parser.add_argument("--plan-dir", default="", help="方案包目录；需要同步 task 时传入")
    parser.add_argument("--sync-to-task", choices=["none", "dry-run", "write"], default="none", help="是否触发 csv -> task 同步")
    parser.add_argument("--conflict-policy", choices=["report-and-stop", "prefer-task", "prefer-csv"], default="report-and-stop")
    parser.add_argument("--dry-run", action="store_true", help="只预览，不做任何写回")
    args = parser.parse_args()

    ctx = load_issue(args.csv, args.id, args.repo_root)
    row_changes: list[str] = []
    for field, value in parse_setters(args.set):
        before = ctx.row.get(field, "")
        update_state_field(ctx.row, field, value)
        row_changes.append(f"{field}: {before or '（空）'} -> {ctx.row.get(field, '')}")
    for token in args.append_note:
        append_note(ctx.row, token)
        row_changes.append(f"notes += {token}")

    if row_changes and args.generate_memory and not (args.write_csv or args.dry_run):
        raise SystemExit("存在待写回的 CSV 变更时，生成 memories 前请显式加 --write-csv 或改用 --dry-run")
    if row_changes and args.generate_commit_message and not (args.write_csv or args.dry_run):
        raise SystemExit("存在待写回的 CSV 变更时，生成 commit message 前请显式加 --write-csv 或改用 --dry-run")

    if row_changes and args.write_csv and not args.dry_run:
        write_issue(ctx)

    memory_path = ""
    commit_path = ""
    sync_status = ""
    script_dir = Path(__file__).resolve().parent

    if args.generate_memory:
        memory_args = [
            "--csv", str(ctx.csv_path),
            "--id", ctx.issue_id,
            "--repo-root", str(ctx.repo_root),
            "--out-dir", args.memory_out_dir,
            "--index-file", args.memory_index_file,
        ]
        if args.update_memory_index:
            memory_args.append("--update-index")
        if args.dry_run:
            memory_args.append("--dry-run")
        code, output = run_python(script_dir / "kb_memory_from_csv.py", memory_args, ctx.repo_root)
        if code != 0:
            return code
        memory_path = output.splitlines()[-1] if output else ""

    if args.generate_commit_message:
        commit_args = [
            "--csv", str(ctx.csv_path),
            "--id", ctx.issue_id,
            "--repo-root", str(ctx.repo_root),
            "--out", args.commit_out,
        ]
        if args.staged:
            commit_args.append("--staged")
        code, output = run_python(script_dir / "commit_message_from_csv.py", commit_args, ctx.repo_root)
        if code != 0:
            return code
        commit_path = output.splitlines()[-1] if output else ""

    if args.sync_to_task != "none":
        if not args.plan_dir:
            raise SystemExit("启用 --sync-to-task 时必须同时提供 --plan-dir")
        plan_path = Path(args.plan_dir)
        if not plan_path.is_absolute():
            plan_path = (ctx.repo_root / plan_path).resolve()
        sync_args = [
            str(plan_path),
            "--path", str(ctx.repo_root),
            "--csv", str(ctx.csv_path),
            "--from", "csv",
            "--to", "task",
            "--conflict-policy", args.conflict_policy,
            "--issue-id", ctx.issue_id,
        ]
        if args.sync_to_task == "dry-run" or args.dry_run:
            sync_args.append("--dry-run")
        code, _ = run_python(script_dir.parent / "sync_task_and_csv_status.py", sync_args, ctx.repo_root)
        if code != 0:
            return code
        sync_status = args.sync_to_task

    summary = issue_summary(ctx)
    suggested = [
        f"python -X utf8 \"{(script_dir / 'kb_memory_from_csv.py').as_posix()}\" --csv \"{summary['csv_path']}\" --id {ctx.issue_id} --update-index",
        f"python -X utf8 \"{(script_dir / 'commit_message_from_csv.py').as_posix()}\" --csv \"{summary['csv_path']}\" --id {ctx.issue_id} --out .git/commit-msg.txt",
    ]
    if args.plan_dir:
        suggested.append(
            f"python -X utf8 \"{(script_dir.parent / 'sync_task_and_csv_status.py').as_posix()}\" \"{args.plan_dir}\" --path \"{ctx.repo_root.as_posix()}\" --csv \"{summary['csv_path']}\" --from csv --to task --dry-run"
        )

    payload = {
        "summary": summary,
        "row_changes": row_changes,
        "csv_written": bool(row_changes and args.write_csv and not args.dry_run),
        "memory_path": memory_path,
        "commit_message_path": commit_path,
        "sync_to_task": sync_status,
        "suggested_commands": suggested,
    }
    content = json.dumps(payload, ensure_ascii=False, indent=2) if args.summary_format == "json" else render_markdown(summary, row_changes, suggested)
    if args.summary_out:
        out_path = Path(args.summary_out)
        if not out_path.is_absolute():
            out_path = (ctx.repo_root / out_path).resolve()
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(content + ("\n" if not content.endswith("\n") else ""), encoding="utf-8")
        print(out_path.as_posix())
        return 0
    print(content)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
