#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""受控同步 HelloAgents_v8 的 outputs/task.md 与 issues/*.csv 状态。"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path

sys.dont_write_bytecode = True

sys.path.insert(0, str(Path(__file__).parent))
from status_sync_common import (
    CONFLICT_POLICY_CODES,
    CSV_BINDING_MODE_CODES,
    SYNC_MODE_CODES,
    infer_task_status_from_csv_row,
    map_task_status_to_csv_fields,
    normalize_enum_code,
    normalize_text,
    parse_task_nodes,
    read_csv_rows,
    upsert_note_token,
    write_csv_rows,
)
from utils import get_workspace_path, script_error_handler, setup_encoding, validate_base_path


def _resolve_latest_package(plan_v2_path: Path) -> Path:
    candidates = [item for item in plan_v2_path.iterdir() if item.is_dir()]
    if not candidates:
        raise FileNotFoundError(f"未找到任何 plan_v2 方案包：{plan_v2_path}")
    return sorted(candidates, key=lambda item: item.name, reverse=True)[0]


def _resolve_plan_dir(repo_root: Path, plan_arg: str | None) -> Path:
    if plan_arg:
        candidate = Path(plan_arg)
        if not candidate.is_absolute():
            candidate = repo_root / candidate
        if candidate.is_file():
            candidate = candidate.parent.parent if candidate.name == "task.md" else candidate.parent
        if not candidate.is_dir():
            raise FileNotFoundError(f"未找到方案包目录：{candidate}")
        return candidate.resolve()
    return _resolve_latest_package(get_workspace_path(str(repo_root)) / "plan_v2")


def _resolve_csv_path(repo_root: Path, csv_arg: str | None) -> Path:
    if not csv_arg:
        raise ValueError("必须通过 --csv 指定 issues/*.csv 路径")
    candidate = Path(csv_arg)
    if not candidate.is_absolute():
        candidate = repo_root / candidate
    if not candidate.exists():
        raise FileNotFoundError(f"未找到 CSV 文件：{candidate}")
    return candidate.resolve()


def _read_manifest_meta(plan_dir: Path) -> dict[str, str]:
    manifest_path = plan_dir / "manifest.md"
    content = manifest_path.read_text(encoding="utf-8") if manifest_path.exists() else ""
    meta: dict[str, str] = {}
    pattern = re.compile(r"^>\s*\*\*@(?P<key>[a-zA-Z0-9_]+):\*\*\s*(?P<value>.*)\s*$", re.MULTILINE)
    for match in pattern.finditer(content):
        meta[match.group("key")] = normalize_text(match.group("value"))
    return meta


def _build_task_node_map(task_content: str) -> dict[str, object]:
    nodes = parse_task_nodes(task_content)
    by_node_id = {node.node_id: node for node in nodes if node.node_id}
    by_task_id = {node.task_id: node for node in nodes}
    return {"nodes": nodes, "by_node_id": by_node_id, "by_task_id": by_task_id}


def _append_conflict(summary: dict, *, code: str, message: str, task_node_id: str = "", issue_id: str = "") -> None:
    summary.setdefault("conflicts", []).append(
        {
            "code": code,
            "message": message,
            "task_node_id": task_node_id,
            "issue_id": issue_id,
        }
    )


def _append_change(summary: dict, *, issue_id: str, task_node_id: str, before: str, after: str, target: str) -> None:
    summary.setdefault("changes", []).append(
        {
            "issue_id": issue_id,
            "task_node_id": task_node_id,
            "before": before,
            "after": after,
            "target": target,
        }
    )


def _selected(issue_id: str, task_node_id: str, issue_filters: set[str], node_filters: set[str]) -> bool:
    if issue_filters and issue_id not in issue_filters:
        return False
    if node_filters and task_node_id not in node_filters:
        return False
    return True


def _apply_task_status_updates(task_content: str, desired_status: dict[str, str], summary: dict) -> str:
    lines = task_content.splitlines()
    nodes = parse_task_nodes(task_content)
    for node in nodes:
        if node.node_id not in desired_status:
            continue
        target_char = desired_status[node.node_id]
        if node.first_checkbox_index < 0:
            _append_conflict(
                summary,
                code="task-node-without-checkbox",
                message=f"task_node_id={node.node_id} 没有可写回的首个 checkbox，已跳过",
                task_node_id=node.node_id,
            )
            continue
        raw_line = lines[node.first_checkbox_index]
        lines[node.first_checkbox_index] = re.sub(r"^(-\s+\[)[ √X\-?](\]\s+)", rf"\1{target_char}\2", raw_line, count=1)
    return "\n".join(lines).rstrip() + "\n"


def _sync_task_to_csv(task_content: str, rows: list[dict[str, str]], summary: dict, policy: str, issue_filters: set[str], node_filters: set[str]) -> None:
    task_nodes = _build_task_node_map(task_content)["by_node_id"]
    seen_node_ids: dict[str, list[str]] = {}
    for row in rows:
        task_node_id = normalize_text(row.get("task_node_id", ""))
        if task_node_id:
            seen_node_ids.setdefault(task_node_id, []).append(normalize_text(row.get("id", "")))
    for task_node_id, issue_ids in seen_node_ids.items():
        if len(issue_ids) > 1:
            _append_conflict(summary, code="duplicate-task-node-id", message=f"CSV 中 task_node_id={task_node_id} 重复绑定多行：{'、'.join(issue_ids)}", task_node_id=task_node_id)
    for row in rows:
        issue_id = normalize_text(row.get("id", ""))
        task_node_id = normalize_text(row.get("task_node_id", ""))
        if not _selected(issue_id, task_node_id, issue_filters, node_filters):
            continue
        if not task_node_id:
            _append_conflict(summary, code="missing-task-node-id", message="CSV 行缺少 task_node_id，无法回链到 task 节点", issue_id=issue_id)
            continue
        node = task_nodes.get(task_node_id)
        if node is None:
            _append_conflict(summary, code="task-node-not-found", message="task.md 中未找到对应 task_node_id", task_node_id=task_node_id, issue_id=issue_id)
            continue
        source_char = node.status_char or ' '
        current_char = infer_task_status_from_csv_row(row)
        if current_char in {'√', 'X', '-'} and current_char != source_char and policy == 'REPORT_AND_STOP':
            _append_conflict(summary, code="state-conflict", message=f"CSV 行当前状态 [{current_char}] 与 task 节点 [{source_char}] 冲突", task_node_id=task_node_id, issue_id=issue_id)
            continue
        if policy == 'PREFER_CSV' and current_char != source_char:
            continue
        if current_char == source_char:
            continue
        before = json.dumps({"dev_state": row.get("dev_state", ""), "notes": row.get("notes", "")}, ensure_ascii=False)
        updated = map_task_status_to_csv_fields(source_char, row)
        row.update(updated)
        _append_change(summary, issue_id=issue_id, task_node_id=task_node_id, before=before, after=json.dumps({"dev_state": row.get("dev_state", ""), "notes": row.get("notes", "")}, ensure_ascii=False), target="csv")


def _sync_csv_to_task(task_content: str, rows: list[dict[str, str]], summary: dict, policy: str, issue_filters: set[str], node_filters: set[str]) -> tuple[str, dict[str, str]]:
    task_map = _build_task_node_map(task_content)
    desired_status: dict[str, str] = {}
    for row in rows:
        issue_id = normalize_text(row.get("id", ""))
        task_node_id = normalize_text(row.get("task_node_id", ""))
        if not _selected(issue_id, task_node_id, issue_filters, node_filters):
            continue
        if not task_node_id:
            _append_conflict(summary, code="missing-task-node-id", message="CSV 行缺少 task_node_id，无法回写 task", issue_id=issue_id)
            continue
        node = task_map["by_node_id"].get(task_node_id)
        if node is None:
            _append_conflict(summary, code="task-node-not-found", message="task.md 中未找到对应 task_node_id", task_node_id=task_node_id, issue_id=issue_id)
            continue
        source_char = infer_task_status_from_csv_row(row)
        current_char = node.status_char or ' '
        if current_char in {'√', 'X', '-'} and current_char != source_char and policy == 'REPORT_AND_STOP':
            _append_conflict(summary, code="state-conflict", message=f"task 节点当前状态 [{current_char}] 与 CSV 解析状态 [{source_char}] 冲突", task_node_id=task_node_id, issue_id=issue_id)
            continue
        if policy == 'PREFER_TASK' and current_char != source_char:
            continue
        if current_char == source_char:
            continue
        desired_status[task_node_id] = source_char
        _append_change(summary, issue_id=issue_id, task_node_id=task_node_id, before=f"[{current_char}]", after=f"[{source_char}]", target="task")
    return _apply_task_status_updates(task_content, desired_status, summary), desired_status


def _preview_csv_to_release_gate(rows: list[dict[str, str]], summary: dict, issue_filters: set[str], node_filters: set[str]) -> None:
    for row in rows:
        issue_id = normalize_text(row.get("id", ""))
        task_node_id = normalize_text(row.get("task_node_id", ""))
        if not _selected(issue_id, task_node_id, issue_filters, node_filters):
            continue
        release_refs = normalize_text(row.get("release_gate_refs", ""))
        evidence_id = normalize_text(row.get("evidence_id", ""))
        if not release_refs or not evidence_id:
            _append_conflict(summary, code="release-gate-mapping-missing", message="缺少 evidence_id 或 release_gate_refs，禁止回写 release-gate", task_node_id=task_node_id, issue_id=issue_id)
            continue
        _append_change(summary, issue_id=issue_id, task_node_id=task_node_id, before=release_refs, after=f"dry-run only / evidence_id={evidence_id}", target="release-gate")


@script_error_handler
def main() -> None:
    setup_encoding()
    parser = argparse.ArgumentParser(description="同步 HelloAgents_v8 task / CSV 状态（支持 dry-run 与受控回写）")
    parser.add_argument("plan", nargs="?", help="方案包目录（不传则默认最新 plan_v2 包）")
    parser.add_argument("--path", default=None, help="项目根目录（默认：当前目录）")
    parser.add_argument("--csv", required=True, help="issues/*.csv 路径（相对项目根目录或绝对路径）")
    parser.add_argument("--from", dest="source", required=True, choices=["task", "csv"], help="同步源：task 或 csv")
    parser.add_argument("--to", dest="target", required=True, choices=["csv", "task", "release-gate"], help="同步目标：csv、task 或 release-gate")
    parser.add_argument("--dry-run", action="store_true", help="仅输出差异与冲突，不写文件")
    parser.add_argument("--conflict-policy", default=None, help="冲突策略：report-and-stop | prefer-task | prefer-csv")
    parser.add_argument("--issue-id", action="append", default=[], help="仅同步指定 issue_id，可重复传入")
    parser.add_argument("--task-node-id", action="append", default=[], help="仅同步指定 task_node_id，可重复传入")
    args = parser.parse_args()

    repo_root = validate_base_path(args.path)
    plan_dir = _resolve_plan_dir(repo_root, args.plan)
    csv_path = _resolve_csv_path(repo_root, args.csv)
    task_path = plan_dir / "outputs/task.md"
    if not task_path.exists():
        raise FileNotFoundError(
            f"未找到 v2 task 视图：{task_path}。"
            "`sync_task_and_csv_status.py` 当前只支持包含 outputs/task.md 的 plan_v2 方案包；"
            "legacy helloagents/plan/* 请先迁移到 plan_v2 再执行状态同步。"
        )

    manifest_meta = _read_manifest_meta(plan_dir)
    mode = normalize_enum_code(manifest_meta.get("status_sync_mode", "")) or "TASK_MASTER"
    enabled = normalize_enum_code(manifest_meta.get("status_sync_enabled", "")) or "FALSE"
    binding_mode = normalize_enum_code(manifest_meta.get("csv_row_binding_mode", "")) or "STRICT"
    if mode not in SYNC_MODE_CODES:
        raise ValueError(f"manifest.md 的 @status_sync_mode 非法：{mode}")
    if binding_mode not in CSV_BINDING_MODE_CODES:
        raise ValueError(f"manifest.md 的 @csv_row_binding_mode 非法：{binding_mode}")
    if mode == "OFF":
        raise ValueError(
            "manifest.md 当前 @status_sync_mode=OFF：该模式显式关闭 task / CSV 状态同步，仅允许快照导出，不允许执行 sync_task_and_csv_status.py。"
        )
    if mode == "LEDGER_MASTER":
        raise ValueError(
            "manifest.md 当前 @status_sync_mode=LEDGER_MASTER：该模式仍为预留语义，当前版本不支持真实同步或真实写回。"
        )
    if binding_mode == "RELAXED":
        raise ValueError(
            "manifest.md 当前 @csv_row_binding_mode=RELAXED：该模式仍为预留语义，当前同步脚本仅支持 STRICT。"
        )

    policy = normalize_enum_code(args.conflict_policy or manifest_meta.get("status_sync_conflict_policy", "") or "report-and-stop") or "REPORT_AND_STOP"
    if policy not in CONFLICT_POLICY_CODES:
        raise ValueError("--conflict-policy 只允许 report-and-stop|prefer-task|prefer-csv")
    if args.source == "task" and args.target != "csv":
        raise ValueError("当前只支持 task -> csv")
    if args.source == "csv" and args.target not in {"task", "release-gate"}:
        raise ValueError("当前只支持 csv -> task 或 csv -> release-gate")
    if args.target == "release-gate" and not args.dry_run:
        raise ValueError("csv -> release-gate 当前仅支持 dry-run 预演，禁止真实写回")

    task_content = task_path.read_text(encoding="utf-8")
    fieldnames, rows = read_csv_rows(csv_path)
    summary = {
        "plan_dir": str(plan_dir),
        "csv_path": str(csv_path),
        "mode": mode,
        "enabled": enabled,
        "binding_mode": binding_mode,
        "source": args.source,
        "target": args.target,
        "dry_run": bool(args.dry_run),
        "conflict_policy": policy.replace("_", "-").lower(),
        "changes": [],
        "conflicts": [],
        "warnings": [],
    }
    issue_filters = {normalize_text(item) for item in args.issue_id if normalize_text(item)}
    node_filters = {normalize_text(item) for item in args.task_node_id if normalize_text(item)}

    if enabled != "TRUE":
        summary["warnings"].append("manifest.md 当前 @status_sync_enabled != TRUE；本次按显式脚本调用执行受控同步，不自动阻断")

    batch_id = f"sync-{datetime.now().strftime('%Y%m%d%H%M%S')}"
    updated_at = datetime.now().isoformat(timespec="seconds")
    if args.source == "task":
        _sync_task_to_csv(task_content, rows, summary, policy, issue_filters, node_filters)
    elif args.target == "task":
        task_content, desired_status = _sync_csv_to_task(task_content, rows, summary, policy, issue_filters, node_filters)
        for row in rows:
            task_node_id = normalize_text(row.get("task_node_id", ""))
            if task_node_id in desired_status:
                row["task_status_snapshot"] = f"[{desired_status[task_node_id]}]"
    else:
        _preview_csv_to_release_gate(rows, summary, issue_filters, node_filters)

    if summary["changes"]:
        for row in rows:
            if not _selected(normalize_text(row.get("id", "")), normalize_text(row.get("task_node_id", "")), issue_filters, node_filters):
                continue
            row["sync_batch_id"] = batch_id
            row["updated_at"] = updated_at
            row["source_mode"] = f"{args.source}->{args.target}"
            row["status_sync_mode_snapshot"] = manifest_meta.get("status_sync_mode", row.get("status_sync_mode_snapshot", ""))
            row["status_sync_enabled_snapshot"] = manifest_meta.get("status_sync_enabled", row.get("status_sync_enabled_snapshot", ""))
            row["status_sync_conflict_policy_snapshot"] = manifest_meta.get("status_sync_conflict_policy", row.get("status_sync_conflict_policy_snapshot", ""))
            row["notes"] = upsert_note_token(row.get("notes", ""), "last_sync_direction", f"{args.source}->{args.target}")

    if summary["conflicts"] and policy == "REPORT_AND_STOP":
        print(json.dumps(summary, ensure_ascii=False, indent=2))
        raise SystemExit(1)

    if not args.dry_run:
        if args.target == "csv" or args.source == "csv":
            write_csv_rows(csv_path, fieldnames, rows)
        if args.target == "task":
            task_path.write_text(task_content, encoding="utf-8")

    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
