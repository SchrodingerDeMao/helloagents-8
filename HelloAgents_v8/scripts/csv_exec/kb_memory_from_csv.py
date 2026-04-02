#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从 CSV 单行生成 HelloAgents_v8 memories 文档。"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime
from pathlib import Path

sys.dont_write_bytecode = True

from csv_exec_common import (
    infer_module_from_refs,
    infer_slug_from_title,
    issue_summary,
    load_issue,
    markdown_list,
    relative_or_abs,
)


def now_local() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def render_doc(summary: dict[str, object], source_csv: str, generated_at: str) -> str:
    states = summary["states"]
    refs = [str(item) for item in summary["refs"]]
    notes = [str(item) for item in summary["notes_tokens"]]
    lines = [
        f"# {summary['id']} {summary['title'] or '(no-title)'}",
        "",
        "> 本文由 `HelloAgents_v8/scripts/csv_exec/kb_memory_from_csv.py` 基于 CSV 单行生成。",
        "",
        "## 基本信息",
        "",
        f"- issue_id: `{summary['id']}`",
        f"- title: {summary['title'] or '(no-title)' }",
        f"- area: {summary['area'] or '未标注'}",
        f"- phase: {summary['phase'] or '未标注'}",
        f"- priority: {summary['priority'] or '未标注'}",
        f"- source_csv: `{source_csv}`",
        f"- generated_at: `{generated_at}`",
        "",
        "## 状态快照",
        "",
        "```text",
        f"dev_state={states['dev_state']}",
        f"review_initial_state={states['review_initial_state']}",
        f"review_regression_state={states['review_regression_state']}",
        f"git_state={states['git_state']}",
        "```",
        "",
        "## 描述（description）",
        "",
        "```text",
        str(summary["description"] or "（空）"),
        "```",
        "",
        "## 验收口径（acceptance_criteria）",
        "",
        "```text",
        str(summary["acceptance_criteria"] or "（空）"),
        "```",
        "",
        "## Review 要求",
        "",
        "### 初审",
        "",
        "```text",
        str(summary["review_initial_requirements"] or "（空）"),
        "```",
        "",
        "### 回归",
        "",
        "```text",
        str(summary["review_regression_requirements"] or "（空）"),
        "```",
        "",
        "## Refs",
        "",
        *markdown_list(refs, "（空；请在 CSV refs 补齐 path:line 证据）"),
        "",
        "## Notes",
        "",
        *markdown_list(notes, "（空）"),
        "",
    ]
    return "\n".join(lines) + "\n"


def ensure_index(index_path: Path) -> None:
    if index_path.exists():
        return
    index_path.parent.mkdir(parents=True, exist_ok=True)
    index_path.write_text(
        "# 功能记忆体索引\n\n"
        "> 说明：每完成一条 CSV issue，可在本目录生成一份记忆体文档。\n\n"
        "## 索引\n\n"
        "| id | title | module | source_csv | memory_doc | status | updated_at |\n"
        "| --- | --- | --- | --- | --- | --- | --- |\n",
        encoding="utf-8",
    )


def upsert_index(index_path: Path, *, summary: dict[str, object], module: str, source_csv: str, doc_rel: str) -> None:
    ensure_index(index_path)
    status = ", ".join(f"{key}={value}" for key, value in summary["states"].items())
    row = (
        f"| {summary['id']} | {summary['title'] or summary['id']} | {module} | `{source_csv}` | `{doc_rel}` | "
        f"{status} | {now_local()} |"
    )
    lines = index_path.read_text(encoding="utf-8").splitlines()
    sep = "| --- | --- | --- | --- | --- | --- | --- |"
    try:
        start = lines.index(sep) + 1
    except ValueError as exc:
        raise SystemExit(f"索引文件格式异常：{index_path}") from exc
    replaced = False
    for index in range(start, len(lines)):
        line = lines[index].strip()
        if not line.startswith("|"):
            continue
        cols = [item.strip() for item in line.strip("|").split("|")]
        if cols and cols[0] == summary["id"]:
            lines[index] = row
            replaced = True
            break
    if not replaced:
        lines.insert(start, row)
    index_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="从 CSV 单行生成功能记忆体文档")
    parser.add_argument("--csv", required=True, help="issues/ 或 ledgers/ CSV 路径")
    parser.add_argument("--id", required=True, help="CSV issue id")
    parser.add_argument("--repo-root", default=".", help="仓库根目录")
    parser.add_argument("--out-dir", default="helloagents/wiki/memories", help="输出目录")
    parser.add_argument("--index-file", default="helloagents/wiki/memories/index.md", help="索引文件路径")
    parser.add_argument("--overwrite", action="store_true", help="覆盖已有文档")
    parser.add_argument("--update-index", action="store_true", help="同时更新索引")
    parser.add_argument("--dry-run", action="store_true", help="只打印目标路径")
    args = parser.parse_args()

    ctx = load_issue(args.csv, args.id, args.repo_root)
    summary = issue_summary(ctx)
    module = infer_module_from_refs(ctx.row.get("refs", ""), ctx.issue_id)
    slug = infer_slug_from_title(ctx.title, ctx.issue_id)
    out_dir = Path(args.out_dir)
    if not out_dir.is_absolute():
        out_dir = (ctx.repo_root / out_dir).resolve()
    doc_path = out_dir / module / f"{ctx.issue_id}_{slug}.md"
    doc_rel = relative_or_abs(ctx.repo_root, doc_path)
    if args.dry_run:
        print(doc_rel)
        return 0

    source_csv = relative_or_abs(ctx.repo_root, ctx.csv_path)
    doc_path.parent.mkdir(parents=True, exist_ok=True)
    if args.overwrite or not doc_path.exists():
        doc_path.write_text(render_doc(summary, source_csv, now_local()), encoding="utf-8")

    if args.update_index:
        index_path = Path(args.index_file)
        if not index_path.is_absolute():
            index_path = (ctx.repo_root / index_path).resolve()
        upsert_index(index_path, summary=summary, module=module, source_csv=source_csv, doc_rel=doc_rel)

    print(doc_rel)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
