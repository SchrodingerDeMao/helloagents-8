#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""HelloAgents_v8 四段链路自动化回归脚本。"""
from __future__ import annotations

import argparse
import csv
import json
import shutil
import subprocess
import sys
import tempfile
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path

sys.dont_write_bytecode = True

from utils import script_error_handler, setup_encoding

DEFAULT_FEATURE = "regression-chain-smoke"
DEFAULT_COMPLEXITY = "LIGHT"
DEFAULT_DELIVERY_MODE = "NORMAL"
DEFAULT_AUDIENCE_SCOPE = "TECHNICAL"
DEFAULT_PROTOTYPE_INTENT = "NOT_REQUIRED"
COMPLETED_CHECKBOX = "[√]"
PENDING_CHECKBOX = "[ ]"
ENCODING = "utf-8"
CSV_ENCODING = "utf-8-sig"


@dataclass
class StepResult:
    name: str
    command: list[str]
    returncode: int
    stdout: str
    stderr: str

def _python_command() -> list[str]:
    return [sys.executable or "python", "-B", "-X", "utf8"]

def _run_step(name: str, command: list[str]) -> StepResult:
    process = subprocess.run(command, capture_output=True, text=True, encoding=ENCODING, errors="replace")
    return StepResult(name=name, command=command, returncode=process.returncode, stdout=process.stdout, stderr=process.stderr)

def _append_step(steps: list[StepResult], name: str, command: list[str]) -> StepResult:
    step = _run_step(name, command)
    steps.append(step)
    if step.returncode:
        raise RuntimeError(
            f"步骤失败: {step.name}\ncommand={step.command}\nstdout={step.stdout}\nstderr={step.stderr}"
        )
    return step

def _resolve_workspace(workspace_dir: str | None) -> tuple[Path, bool]:
    if workspace_dir:
        workspace = Path(workspace_dir).expanduser().resolve()
        workspace.mkdir(parents=True, exist_ok=True)
        if any(workspace.iterdir()):
            raise ValueError(f"workspace_dir 必须为空目录: {workspace}")
        return workspace, False
    return Path(tempfile.mkdtemp(prefix="ha_v8_regression_chain_")), True

def _find_latest_package(workspace_root: Path) -> Path:
    plan_v2_dir = workspace_root / "helloagents" / "plan_v2"
    candidates = sorted((item for item in plan_v2_dir.iterdir() if item.is_dir()), key=lambda item: item.name)
    if not candidates:
        raise FileNotFoundError(f"未生成 plan_v2 方案包: {plan_v2_dir}")
    return candidates[-1]

def _read_csv_rows(csv_path: Path) -> tuple[list[str], list[dict[str, str]]]:
    with csv_path.open("r", encoding=CSV_ENCODING, newline="") as handle:
        reader = csv.DictReader(handle)
        return list(reader.fieldnames or []), [{key: value or "" for key, value in row.items()} for row in reader]

def _write_csv_rows(csv_path: Path, fieldnames: list[str], rows: list[dict[str, str]]) -> None:
    with csv_path.open("w", encoding=CSV_ENCODING, newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

def _find_row_by_task_node_id(rows: list[dict[str, str]], task_node_id: str) -> dict[str, str]:
    row = next((item for item in rows if item.get("task_node_id") == task_node_id), None)
    if row is None:
        raise ValueError(f"CSV 未找到 task_node_id={task_node_id}")
    return row

def _pick_writeback_rows(rows: list[dict[str, str]]) -> tuple[dict[str, str], dict[str, str]]:
    candidates = [row for row in rows if row.get("task_node_id")]
    if len(candidates) < 2:
        raise ValueError("CSV 可用于写回校验的任务不足 2 条")
    return candidates[0], candidates[1]

def _marker_index(lines: list[str], task_node_id: str) -> int:
    marker = f"<!-- HA_TASK_NODE_ID: {task_node_id} -->"
    index = next((idx for idx, line in enumerate(lines) if line.strip() == marker), -1)
    if index < 0:
        raise ValueError(f"未找到 task_node_id: {task_node_id}")
    return index

def _replace_checkbox(line: str, checkbox: str) -> str:
    if PENDING_CHECKBOX in line:
        return line.replace(PENDING_CHECKBOX, checkbox, 1)
    if COMPLETED_CHECKBOX in line:
        return line.replace(COMPLETED_CHECKBOX, checkbox, 1)
    return line

def _set_task_status(task_path: Path, task_node_id: str, checkbox: str) -> None:
    lines = task_path.read_text(encoding=ENCODING).splitlines()
    for index in range(_marker_index(lines, task_node_id) + 1, len(lines)):
        stripped = lines[index].lstrip()
        if stripped.startswith("- ["):
            lines[index] = _replace_checkbox(lines[index], checkbox)
            task_path.write_text("\n".join(lines) + "\n", encoding=ENCODING)
            return
    raise ValueError(f"task_node_id 后未找到 checkbox 行: {task_node_id}")

def _task_status_matches(task_path: Path, task_node_id: str, checkbox: str) -> bool:
    lines = task_path.read_text(encoding=ENCODING).splitlines()
    for index in range(_marker_index(lines, task_node_id) + 1, len(lines)):
        stripped = lines[index].lstrip()
        if stripped.startswith("- ["):
            return stripped.startswith(f"- {checkbox}")
    return False

def _mark_csv_row_completed(csv_path: Path, task_node_id: str) -> dict[str, str]:
    fieldnames, rows = _read_csv_rows(csv_path)
    row = _find_row_by_task_node_id(rows, task_node_id)
    row["dev_state"] = "已完成"
    row["task_status_snapshot"] = COMPLETED_CHECKBOX
    row["updated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    row["notes"] = "task_status=[√]; regression_writeback=csv_to_task"
    _write_csv_rows(csv_path, fieldnames, rows)
    return row

def _artifact_state(package_dir: Path, csv_path: Path) -> dict[str, bool]:
    outputs_dir = package_dir / "outputs"
    return {
        "manifest_exists": (package_dir / "manifest.md").exists(),
        "outputs_why_exists": (outputs_dir / "why.md").exists(),
        "outputs_how_exists": (outputs_dir / "how.md").exists(),
        "outputs_task_exists": (outputs_dir / "task.md").exists(),
        "csv_exists": csv_path.exists(),
    }

def _script_cmd(script_dir: Path, script_name: str, *args: object) -> list[str]:
    return [*_python_command(), str(script_dir / script_name), *[str(item) for item in args]]

def _sync_command(
    script_dir: Path,
    workspace_root: Path,
    package_dir: Path,
    csv_path: Path,
    from_side: str,
    to_side: str,
    *,
    dry_run: bool,
    conflict_policy: str,
    task_node_id: str | None = None,
) -> list[str]:
    command = _script_cmd(
        script_dir,
        "sync_task_and_csv_status.py",
        package_dir,
        "--path",
        workspace_root,
        "--csv",
        csv_path,
        "--from",
        from_side,
        "--to",
        to_side,
        "--conflict-policy",
        conflict_policy,
    )
    if dry_run:
        command.append("--dry-run")
    if task_node_id:
        command.extend(["--task-node-id", task_node_id])
    return command

def _run_writeback_checks(
    script_dir: Path,
    workspace_root: Path,
    package_dir: Path,
    csv_path: Path,
    steps: list[StepResult],
) -> dict[str, str]:
    _, rows = _read_csv_rows(csv_path)
    csv_source_row, task_source_row = _pick_writeback_rows(rows)
    task_path = package_dir / "outputs" / "task.md"
    csv_task_node_id = csv_source_row["task_node_id"]
    task_task_node_id = task_source_row["task_node_id"]
    _mark_csv_row_completed(csv_path, csv_task_node_id)
    _append_step(
        steps,
        "sync_csv_to_task_writeback",
        _sync_command(script_dir, workspace_root, package_dir, csv_path, "csv", "task", dry_run=False, conflict_policy="prefer-csv", task_node_id=csv_task_node_id),
    )
    if not _task_status_matches(task_path, csv_task_node_id, COMPLETED_CHECKBOX):
        raise RuntimeError(f"csv -> task 写回失败: {csv_task_node_id}")
    _set_task_status(task_path, task_task_node_id, COMPLETED_CHECKBOX)
    _append_step(
        steps,
        "sync_task_to_csv_writeback",
        _sync_command(script_dir, workspace_root, package_dir, csv_path, "task", "csv", dry_run=False, conflict_policy="prefer-task", task_node_id=task_task_node_id),
    )
    _, latest_rows = _read_csv_rows(csv_path)
    latest_row = _find_row_by_task_node_id(latest_rows, task_task_node_id)
    if latest_row.get("task_status_snapshot") != COMPLETED_CHECKBOX:
        raise RuntimeError(f"task -> csv 写回失败: {task_task_node_id}")
    return {"csv_to_task_task_node_id": csv_task_node_id, "task_to_csv_task_node_id": task_task_node_id}

def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="HelloAgents_v8 整链回归脚本")
    parser.add_argument("--workspace-dir", help="自定义回归工作区目录（必须为空目录；不传则自动创建临时目录）")
    parser.add_argument("--feature", default=DEFAULT_FEATURE, help=f"create_package 的 feature 名称（默认: {DEFAULT_FEATURE}）")
    parser.add_argument("--skip-writeback", action="store_true", help="跳过真实 csv/task 双向写回校验，仅执行 dry-run")
    parser.add_argument("--skip-validate", action="store_true", help="跳过 validate_package 校验")
    parser.add_argument("--cleanup", action="store_true", help="成功后删除本次回归工作区（失败时保留）")
    return parser.parse_args()


@script_error_handler
def main() -> int:
    setup_encoding()
    args = _parse_args()
    script_dir = Path(__file__).resolve().parent
    workspace_root, auto_workspace = _resolve_workspace(args.workspace_dir)
    csv_path = workspace_root / "helloagents" / "issues" / "regression-chain.csv"
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    steps: list[StepResult] = []
    _append_step(
        steps,
        "create_package",
        _script_cmd(
            script_dir,
            "create_package.py",
            args.feature,
            "--path",
            workspace_root,
            "--type",
            "implementation",
            "--complexity-initial",
            DEFAULT_COMPLEXITY,
            "--complexity-review",
            DEFAULT_COMPLEXITY,
            "--delivery-mode",
            DEFAULT_DELIVERY_MODE,
            "--audience-scope",
            DEFAULT_AUDIENCE_SCOPE,
            "--prototype-intent",
            DEFAULT_PROTOTYPE_INTENT,
        ),
    )
    package_dir = _find_latest_package(workspace_root)
    _append_step(steps, "harden_package", _script_cmd(script_dir, "harden_package.py", package_dir.name, "--path", workspace_root))
    _append_step(steps, "export_plan_to_issues_csv", _script_cmd(script_dir, "export_plan_to_issues_csv.py", package_dir, "--path", workspace_root, "--out", csv_path))
    _append_step(steps, "sync_task_to_csv_dry_run", _sync_command(script_dir, workspace_root, package_dir, csv_path, "task", "csv", dry_run=True, conflict_policy="report-and-stop"))
    _append_step(steps, "sync_csv_to_task_dry_run", _sync_command(script_dir, workspace_root, package_dir, csv_path, "csv", "task", dry_run=True, conflict_policy="report-and-stop"))
    writeback_summary = {} if args.skip_writeback else _run_writeback_checks(script_dir, workspace_root, package_dir, csv_path, steps)
    if not args.skip_validate:
        _append_step(steps, "validate_package", _script_cmd(script_dir, "validate_package.py", "--path", workspace_root, "--issues-csv", csv_path, package_dir.name))
    summary = {
        "script": "run_regression_chain",
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "feature": args.feature,
        "workspace_root": str(workspace_root),
        "workspace_source": "temp" if auto_workspace else "explicit",
        "package_dir": str(package_dir),
        "csv_path": str(csv_path),
        "cleanup_requested": args.cleanup,
        "writeback_performed": not args.skip_writeback,
        "validate_performed": not args.skip_validate,
        "artifacts": _artifact_state(package_dir, csv_path),
        "writeback": writeback_summary,
        "steps": [asdict(step) for step in steps],
        "cleanup_performed": False,
    }
    if args.cleanup:
        shutil.rmtree(workspace_root)
        summary["cleanup_performed"] = True
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
