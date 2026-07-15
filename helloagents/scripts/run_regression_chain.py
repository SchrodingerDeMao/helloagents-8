#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""HelloAgents（v9）脚本链路自动化回归脚本。

目标：用临时工作区跑通关键脚本链路，尽早发现模板/脚本/绑定配置回归。

说明：
- 本脚本只依赖 Python 标准库（以及同目录 `utils.py` 用于 UTF-8 输出配置）。
- 默认会创建临时工作区；失败时会保留工作区，便于排查。
- 输出为 JSON（包含每步命令、stdout/stderr 与返回码）。
"""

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

from utils import configure_utf8_io

sys.dont_write_bytecode = True

configure_utf8_io()

ENCODING = "utf-8"
DEFAULT_FEATURE = "regression-chain-smoke"

CREATE_PACKAGE_PHASE_A_BASE_ARGS: list[str] = [
    "--delivery-intent",
    "FULLSTACK",
    "--prototype-mode",
    "FRONTEND_AS_PROTOTYPE",
    "--phase",
    "A",
    "--requirement-score",
    "0",
    "--frontend-stack",
    "UNKNOWN",
    "--backend-stack",
    "UNKNOWN",
]

SCENARIOS: list[tuple[str, str, str]] = [
    ("min_flat", "MINIMAL_REQUIRED", "FLAT"),
    ("std_flat", "STANDARD", "FLAT"),
    ("min_tree", "MINIMAL_REQUIRED", "TREE"),
    ("std_tree", "STANDARD", "TREE"),
]

ADVANCE_PHASE_TO_E_ARGS: list[str] = [
    "--to",
    "E",
    "--score",
    "9",
    "--enable",
    "frontend/static,backend/implementation",
]


@dataclass(frozen=True)
class StepResult:
    name: str
    command: list[str]
    returncode: int
    stdout: str
    stderr: str
    expected: str  # success | failure


def _python_command() -> list[str]:
    return [sys.executable or "python", "-B", "-X", "utf8"]


def _run_step(*, name: str, command: list[str], cwd: Path, expected: str) -> StepResult:
    proc = subprocess.run(
        command,
        cwd=str(cwd),
        capture_output=True,
        text=True,
        encoding=ENCODING,
        errors="replace",
    )
    return StepResult(
        name=name,
        command=command,
        returncode=proc.returncode,
        stdout=proc.stdout or "",
        stderr=proc.stderr or "",
        expected=expected,
    )


def _append_step(
    steps: list[StepResult],
    *,
    name: str,
    command: list[str],
    cwd: Path,
    expect_success: bool = True,
) -> StepResult:
    expected = "success" if expect_success else "failure"
    step = _run_step(name=name, command=command, cwd=cwd, expected=expected)
    steps.append(step)
    if expect_success and step.returncode != 0:
        raise RuntimeError(
            "\n".join(
                [
                    f"步骤失败：{step.name}",
                    f"expected=0 actual={step.returncode}",
                    f"command={' '.join(step.command)}",
                    "---- stdout ----",
                    step.stdout.strip(),
                    "---- stderr ----",
                    step.stderr.strip(),
                ]
            ).strip()
        )
    if not expect_success and step.returncode == 0:
        raise RuntimeError(
            "\n".join(
                [
                    f"步骤应失败但成功：{step.name}",
                    f"command={' '.join(step.command)}",
                    "---- stdout ----",
                    step.stdout.strip(),
                ]
            ).strip()
        )
    return step


def _append_internal_step(*, steps: list[StepResult], name: str, detail: str) -> None:
    steps.append(
        StepResult(
            name=name,
            command=["(internal)"],
            returncode=0,
            stdout=detail,
            stderr="",
            expected="success",
        )
    )


def _resolve_workspace(workspace_dir: str | None) -> tuple[Path, bool]:
    if not workspace_dir:
        return Path(tempfile.mkdtemp(prefix="ha_v9_regression_chain_")).resolve(), True

    workspace = Path(workspace_dir).expanduser().resolve()
    workspace.mkdir(parents=True, exist_ok=True)
    if any(workspace.iterdir()):
        raise ValueError(f"workspace_dir 必须为空目录：{workspace}")
    return workspace, False


def _last_non_empty_line(text: str) -> str:
    for line in reversed((text or "").splitlines()):
        if line.strip():
            return line.strip()
    return ""


def _script_cmd(scripts_dir: Path, script_name: str, *args: object) -> list[str]:
    return [*_python_command(), str(scripts_dir / script_name), *[str(item) for item in args]]


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="HelloAgents v9 脚本链路自动化回归")
    parser.add_argument("--workspace-dir", help="自定义回归工作区目录（必须为空目录；不传则自动创建临时目录）")
    parser.add_argument("--feature", default=DEFAULT_FEATURE, help=f"create_package 的 feature 名称（默认: {DEFAULT_FEATURE}）")
    parser.add_argument("--cleanup", action="store_true", help="成功后删除本次回归工作区（失败时保留）")
    return parser.parse_args()


def _create_package_phase_a(
    *,
    steps: list[StepResult],
    scripts_dir: Path,
    workspace_root: Path,
    feature: str,
    scenario_id: str,
    integration_profile: str,
    plan_topology: str,
) -> Path:
    scenario_feature = f"{feature}-{scenario_id}"
    create = _append_step(
        steps,
        name=f"{scenario_id}:create_package_phase_A",
        command=_script_cmd(
            scripts_dir,
            "create_package.py",
            scenario_feature,
            "--path",
            workspace_root,
            *CREATE_PACKAGE_PHASE_A_BASE_ARGS,
            "--integration-profile",
            integration_profile,
            "--plan-topology",
            plan_topology,
        ),
        cwd=scripts_dir,
    )
    raw_package = _last_non_empty_line(create.stdout)
    if not raw_package:
        raise RuntimeError("create_package 未输出方案包路径")
    package_root = Path(raw_package).expanduser().resolve()
    if not package_root.exists():
        raise RuntimeError(f"create_package 输出的方案包不存在：{package_root}")
    detail = _inject_trace_tokens_for_plan_tree_regression(package_root=package_root)
    _append_internal_step(steps=steps, name=f"{scenario_id}:inject_trace_tokens", detail=detail)
    return package_root


def _inject_trace_tokens_for_plan_tree_regression(*, package_root: Path) -> str:
    """为 plan-tree.html 回归断言注入稳定的 traceId token（REQ + anchor）。"""
    ledger_path = package_root / "ledgers" / "data" / "schema-baseline" / "ledger.csv"
    if not ledger_path.exists():
        raise FileNotFoundError(f"缺少台账：{ledger_path}")
    with ledger_path.open("r", encoding=ENCODING, newline="") as f:
        reader = csv.DictReader(f)
        header = list(reader.fieldnames or [])
        rows = [dict(r) for r in reader]
    if "traceId" not in {h.strip() for h in header}:
        raise RuntimeError(f"台账缺少列 traceId：{ledger_path}")
    if not rows:
        raise RuntimeError(f"台账为空：{ledger_path}")
    rows[0]["traceId"] = "REQ-001|SC-REG-001"
    if len(rows) > 1:
        rows[1]["traceId"] = "REQ-001|REQ-002|SC-REG-002"
    with ledger_path.open("w", encoding=ENCODING, newline="") as f:
        writer = csv.DictWriter(f, fieldnames=header, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    rel = str(ledger_path.relative_to(package_root)).replace("\\", "/")
    return f"patched: {rel} (row1=REQ-001|SC-REG-001, row2=REQ-001|REQ-002|SC-REG-002)"


def _assert_plan_tree_html_v2(*, package_root: Path, scenario_id: str) -> str:
    html_path = package_root / "outputs" / "plan-tree.html"
    if not html_path.exists():
        raise RuntimeError(f"缺少输出：{html_path}")
    html = html_path.read_text(encoding=ENCODING, errors="replace")
    required = [
        'data-ha-plan-tree="v2"',
        'id="ha-plan-tree-data"',
        'data-view="module"',
        'data-view="req"',
        'data-view="anchor"',
        'data-view="task_id"',
        "bindControls();",
        "rerender();",
        "</html>",
    ]
    missing = [s for s in required if s not in html]
    if missing:
        raise RuntimeError(f"plan-tree.html 关键标记缺失：{missing}")
    if "REQ-001" not in html or "SC-REG-001" not in html:
        raise RuntimeError("plan-tree.html 未包含注入的 traceId token（REQ-001 / SC-REG-001）")
    if scenario_id.endswith("_tree") and "未展开层级" not in html:
        raise RuntimeError("TREE 场景应出现“未展开层级”提示，但未命中")
    return "asserted: outputs/plan-tree.html (v2 markers + traceId tokens)"


def _phase_a_smoke(
    *,
    steps: list[StepResult],
    scripts_dir: Path,
    workspace_root: Path,
    package_root: Path,
    scenario_id: str,
    include_kb: bool,
) -> None:
    _append_step(
        steps,
        name=f"{scenario_id}:validate_package_phase_A",
        command=_script_cmd(scripts_dir, "validate_package.py", str(package_root), "--path", workspace_root),
        cwd=scripts_dir,
    )
    _append_step(
        steps,
        name=f"{scenario_id}:harden_package_phase_A",
        command=_script_cmd(scripts_dir, "harden_package.py", str(package_root), "--path", workspace_root),
        cwd=scripts_dir,
    )
    detail = _assert_plan_tree_html_v2(package_root=package_root, scenario_id=scenario_id)
    _append_internal_step(steps=steps, name=f"{scenario_id}:assert_plan_tree_html", detail=detail)
    _append_step(
        steps,
        name=f"{scenario_id}:continue_package_show_only",
        command=_script_cmd(scripts_dir, "continue_package.py", str(package_root), "--path", workspace_root),
        cwd=scripts_dir,
    )
    if include_kb:
        _append_step(
            steps,
            name="kb_upgradewiki_init",
            command=_script_cmd(scripts_dir, "upgradewiki.py", "--init", "--path", workspace_root),
            cwd=scripts_dir,
        )
        _append_step(
            steps,
            name="kb_upgradewiki_scan",
            command=_script_cmd(scripts_dir, "upgradewiki.py", "--scan", "--path", workspace_root),
            cwd=scripts_dir,
        )


def _phase_e_smoke(
    *,
    steps: list[StepResult],
    scripts_dir: Path,
    workspace_root: Path,
    package_root: Path,
    scenario_id: str,
    include_gate_fail_case: bool,
) -> None:
    if include_gate_fail_case:
        _append_step(
            steps,
            name="advance_phase_gate_expected_fail",
            command=_script_cmd(
                scripts_dir, "advance_phase.py", str(package_root), "--path", workspace_root, "--to", "E"
            ),
            cwd=scripts_dir,
            expect_success=False,
        )
    _append_step(
        steps,
        name=f"{scenario_id}:advance_phase_to_E_success",
        command=_script_cmd(scripts_dir, "advance_phase.py", str(package_root), "--path", workspace_root, *ADVANCE_PHASE_TO_E_ARGS),
        cwd=scripts_dir,
    )
    _append_step(
        steps,
        name=f"{scenario_id}:validate_package_phase_E",
        command=_script_cmd(scripts_dir, "validate_package.py", str(package_root), "--path", workspace_root),
        cwd=scripts_dir,
    )
    _append_step(
        steps,
        name=f"{scenario_id}:continue_package_phase_E_show_only",
        command=_script_cmd(scripts_dir, "continue_package.py", str(package_root), "--path", workspace_root),
        cwd=scripts_dir,
    )


def _mark_ledger_all_done(*, ledger_path: Path) -> None:
    with ledger_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        header = list(reader.fieldnames or [])
        rows = [dict(r) for r in reader]
    if "state" not in header:
        raise RuntimeError(f"ledger 缺少 state 列：{ledger_path}")
    for row in rows:
        row["state"] = "DONE"
    with ledger_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=header, extrasaction="ignore", lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def _mark_ledger_all_todo(*, ledger_path: Path) -> None:
    with ledger_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        header = list(reader.fieldnames or [])
        rows = [dict(r) for r in reader]
    if "state" not in header:
        raise RuntimeError(f"ledger 缺少 state 列：{ledger_path}")
    for row in rows:
        row["state"] = "TODO"
    with ledger_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=header, extrasaction="ignore", lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def _pick_smart_split_parent(*, ledger_path: Path, preferred_prefix: str) -> str:
    with ledger_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        rows = [dict(r) for r in reader]
    ids = [(row.get("task_node_id") or "").strip() for row in rows if (row.get("task_node_id") or "").strip()]
    if not ids:
        raise RuntimeError(f"ledger 无 task_node_id：{ledger_path}")

    id_set = set(ids)
    leaves: list[str] = []
    for task_node_id in ids:
        has_child = any(other.startswith(task_node_id + ".") for other in id_set if other != task_node_id)
        if not has_child:
            leaves.append(task_node_id)
    if not leaves:
        leaves = ids

    preferred = [node for node in leaves if node.startswith(preferred_prefix)]
    return preferred[0] if preferred else leaves[0]


def _count_immediate_children(*, ledger_path: Path, parent_task_node_id: str) -> int:
    with ledger_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        rows = [dict(r) for r in reader]
    ids = [(row.get("task_node_id") or "").strip() for row in rows if (row.get("task_node_id") or "").strip()]
    prefix = parent_task_node_id + "."
    parent_depth = parent_task_node_id.count(".")
    child_depth = parent_depth + 1
    return sum(1 for task_node_id in ids if task_node_id.startswith(prefix) and task_node_id.count(".") == child_depth)


def _set_ledger_task_state(*, ledger_path: Path, task_node_id: str, state: str) -> None:
    with ledger_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        header = list(reader.fieldnames or [])
        rows = [dict(r) for r in reader]
    if "state" not in header:
        raise RuntimeError(f"ledger 缺少 state 列：{ledger_path}")
    hit = False
    for row in rows:
        if (row.get("task_node_id") or "").strip() == task_node_id:
            row["state"] = state
            hit = True
            break
    if not hit:
        raise RuntimeError(f"未找到 task_node_id：{task_node_id} ({ledger_path})")
    with ledger_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=header, extrasaction="ignore", lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def _list_plan_packages(workspace_root: Path) -> set[Path]:
    plan_root = workspace_root / "helloagents" / "plan"
    if not plan_root.exists():
        return set()
    return {p.resolve() for p in plan_root.iterdir() if p.is_dir()}


def _tree_expand_smoke(
    *,
    steps: list[StepResult],
    scripts_dir: Path,
    workspace_root: Path,
    package_root: Path,
    scenario_id: str,
) -> None:
    # 让阶段2门禁通过：把前端/后端实现台账全部置为 DONE（仅用于回归链路；真实项目不要这样做）
    fe_ledger = package_root / "ledgers" / "frontend" / "static" / "ledger.csv"
    be_ledger = package_root / "ledgers" / "backend" / "implementation" / "ledger.csv"
    _mark_ledger_all_done(ledger_path=fe_ledger)
    _mark_ledger_all_done(ledger_path=be_ledger)
    _append_internal_step(
        steps=steps,
        name=f"{scenario_id}:internal_mark_impl_ledgers_done",
        detail="marked frontend/static + backend/implementation ledgers state=DONE",
    )

    # 生成对接模块（phase -> G，会自动启用 integration/fe-be 并 harden）
    _append_step(
        steps,
        name=f"{scenario_id}:continue_package_select_integration_apply",
        command=_script_cmd(
            scripts_dir, "continue_package.py", str(package_root), "--path", workspace_root, "--select", "integration", "--apply"
        ),
        cwd=scripts_dir,
    )
    integration_ledger = package_root / "ledgers" / "integration" / "fe-be" / "ledger.csv"
    if not integration_ledger.exists():
        raise RuntimeError(f"integration ledger 未生成：{integration_ledger}")

    # 回归链路的 expand-tree 会插入子任务（state=TODO）。为避免“父 DONE / 子 TODO”的 TREE 父子 state 不一致告警，先复位实现台账为 TODO。
    _mark_ledger_all_todo(ledger_path=fe_ledger)
    _mark_ledger_all_todo(ledger_path=be_ledger)
    _append_internal_step(
        steps=steps,
        name=f"{scenario_id}:internal_reset_impl_ledgers_todo_before_expand_tree",
        detail="reset frontend/static + backend/implementation ledgers state=TODO (avoid TREE parent/child warnings after expand-tree)",
    )

    # expand-tree dry-run + apply + idempotent（覆盖 all：含 data + integration + frontend + backend）
    _append_step(
        steps,
        name=f"{scenario_id}:expand_tree_all_dry_run",
        command=_script_cmd(
            scripts_dir, "continue_package.py", str(package_root), "--path", workspace_root, "--expand-tree", "all"
        ),
        cwd=scripts_dir,
    )
    _append_step(
        steps,
        name=f"{scenario_id}:expand_tree_all_apply",
        command=_script_cmd(
            scripts_dir,
            "continue_package.py",
            str(package_root),
            "--path",
            workspace_root,
            "--expand-tree",
            "all",
            "--apply",
            "--yes",
        ),
        cwd=scripts_dir,
    )
    _append_step(
        steps,
        name=f"{scenario_id}:expand_tree_all_idempotent",
        command=_script_cmd(
            scripts_dir,
            "continue_package.py",
            str(package_root),
            "--path",
            workspace_root,
            "--expand-tree",
            "all",
            "--apply",
            "--yes",
        ),
        cwd=scripts_dir,
    )
    _append_step(
        steps,
        name=f"{scenario_id}:validate_package_after_expand_tree",
        command=_script_cmd(scripts_dir, "validate_package.py", str(package_root), "--path", workspace_root),
        cwd=scripts_dir,
    )

    smart_parent = _pick_smart_split_parent(ledger_path=integration_ledger, preferred_prefix="INT-FE-BE-001")
    _append_internal_step(
        steps=steps,
        name=f"{scenario_id}:internal_pick_smart_split_parent",
        detail=f"smart_split_parent={smart_parent}",
    )
    _append_step(
        steps,
        name=f"{scenario_id}:smart_split_tree_dry_run",
        command=_script_cmd(
            scripts_dir,
            "continue_package.py",
            str(package_root),
            "--path",
            workspace_root,
            "--smart-split-tree",
            smart_parent,
            "--recommend",
            "heuristic",
            "--split-profile",
            "tight",
        ),
        cwd=scripts_dir,
    )
    _append_step(
        steps,
        name=f"{scenario_id}:smart_split_tree_prompt_dry_run",
        command=_script_cmd(
            scripts_dir,
            "continue_package.py",
            str(package_root),
            "--path",
            workspace_root,
            "--smart-split-tree",
            smart_parent,
            "--recommend",
            "prompt",
            "--split-profile",
            "tight",
        ),
        cwd=scripts_dir,
    )
    _append_step(
        steps,
        name=f"{scenario_id}:smart_split_tree_apply",
        command=_script_cmd(
            scripts_dir,
            "continue_package.py",
            str(package_root),
            "--path",
            workspace_root,
            "--smart-split-tree",
            smart_parent,
            "--recommend",
            "heuristic",
            "--split-profile",
            "tight",
            "--apply",
            "--yes",
        ),
        cwd=scripts_dir,
    )
    child_count = _count_immediate_children(ledger_path=integration_ledger, parent_task_node_id=smart_parent)
    if child_count < 2 or child_count > 3:
        raise RuntimeError(f"smart-split tight 预期生成 2-3 个子任务，实际：{child_count}（parent={smart_parent}）")
    _append_internal_step(
        steps=steps,
        name=f"{scenario_id}:internal_smart_split_tight_children_count",
        detail=f"smart-split tight children={child_count} parent={smart_parent}",
    )
    _append_step(
        steps,
        name=f"{scenario_id}:smart_split_tree_idempotent",
        command=_script_cmd(
            scripts_dir,
            "continue_package.py",
            str(package_root),
            "--path",
            workspace_root,
            "--smart-split-tree",
            smart_parent,
            "--recommend",
            "heuristic",
            "--split-profile",
            "tight",
            "--apply",
            "--yes",
        ),
        cwd=scripts_dir,
    )
    _append_step(
        steps,
        name=f"{scenario_id}:smart_split_tree_legacy_mode_expected_fail",
        command=_script_cmd(
            scripts_dir,
            "continue_package.py",
            str(package_root),
            "--path",
            workspace_root,
            "--smart-split-tree",
            smart_parent,
            "--recommend",
            "legacy-external",
        ),
        cwd=scripts_dir,
        expect_success=False,
    )

    before_packages = _list_plan_packages(workspace_root)
    _append_step(
        steps,
        name=f"{scenario_id}:create_subpackage_dry_run",
        command=_script_cmd(
            scripts_dir,
            "create_subpackage.py",
            f"{scenario_id}-child",
            "--path",
            workspace_root,
            "--parent-package",
            str(package_root),
            "--parent-task-node-id",
            smart_parent,
            "--parent-ledger-id",
            "integration/fe-be",
            "--child-plan-topology",
            "TREE",
        ),
        cwd=scripts_dir,
    )
    _append_step(
        steps,
        name=f"{scenario_id}:create_subpackage_apply",
        command=_script_cmd(
            scripts_dir,
            "create_subpackage.py",
            f"{scenario_id}-child",
            "--path",
            workspace_root,
            "--parent-package",
            str(package_root),
            "--parent-task-node-id",
            smart_parent,
            "--parent-ledger-id",
            "integration/fe-be",
            "--child-plan-topology",
            "TREE",
            "--apply",
            "--yes",
        ),
        cwd=scripts_dir,
    )
    after_packages = _list_plan_packages(workspace_root)
    created = sorted(after_packages - before_packages)
    if len(created) != 1:
        raise RuntimeError(
            f"create_subpackage 预期新增 1 个子包，实际新增 {len(created)} 个：{[str(p) for p in created]}"
        )
    child_package = created[0]
    child_package_posix = str(child_package).replace("\\", "/")
    _append_internal_step(
        steps=steps,
        name=f"{scenario_id}:internal_child_package_created",
        detail=f"child_package={child_package_posix}",
    )

    _append_step(
        steps,
        name=f"{scenario_id}:validate_child_package_after_create_subpackage",
        command=_script_cmd(scripts_dir, "validate_package.py", str(child_package), "--path", workspace_root),
        cwd=scripts_dir,
    )

    _set_ledger_task_state(ledger_path=integration_ledger, task_node_id=smart_parent, state="DONE")
    _append_internal_step(
        steps=steps,
        name=f"{scenario_id}:internal_set_parent_row_done_for_gating_fail_case",
        detail=f"set integration task `{smart_parent}` state=DONE",
    )
    _append_step(
        steps,
        name=f"{scenario_id}:validate_parent_package_finalized_expected_fail_when_child_unfinished",
        command=_script_cmd(
            scripts_dir, "validate_package.py", str(package_root), "--path", workspace_root, "--require-finalized"
        ),
        cwd=scripts_dir,
        expect_success=False,
    )
    _set_ledger_task_state(ledger_path=integration_ledger, task_node_id=smart_parent, state="TODO")
    _append_internal_step(
        steps=steps,
        name=f"{scenario_id}:internal_restore_parent_row_todo_after_gating_fail_case",
        detail=f"restore integration task `{smart_parent}` state=TODO",
    )


def _run_chain(*, steps: list[StepResult], scripts_dir: Path, workspace_root: Path, feature: str) -> list[Path]:
    _append_step(
        steps,
        name="check_bindings",
        command=_script_cmd(scripts_dir, "check_bindings.py", "--all-modes"),
        cwd=scripts_dir,
    )
    packages: list[Path] = []
    include_gate_fail = True
    include_kb = True
    for scenario_id, integration_profile, plan_topology in SCENARIOS:
        package_root = _create_package_phase_a(
            steps=steps,
            scripts_dir=scripts_dir,
            workspace_root=workspace_root,
            feature=feature,
            scenario_id=scenario_id,
            integration_profile=integration_profile,
            plan_topology=plan_topology,
        )
        packages.append(package_root)
        _phase_a_smoke(
            steps=steps,
            scripts_dir=scripts_dir,
            workspace_root=workspace_root,
            package_root=package_root,
            scenario_id=scenario_id,
            include_kb=include_kb,
        )
        _phase_e_smoke(
            steps=steps,
            scripts_dir=scripts_dir,
            workspace_root=workspace_root,
            package_root=package_root,
            scenario_id=scenario_id,
            include_gate_fail_case=include_gate_fail,
        )
        include_gate_fail = False
        include_kb = False
        if plan_topology == "TREE":
            _tree_expand_smoke(
                steps=steps,
                scripts_dir=scripts_dir,
                workspace_root=workspace_root,
                package_root=package_root,
                scenario_id=scenario_id,
            )
    return packages


def main() -> int:
    args = _parse_args()
    scripts_dir = Path(__file__).resolve().parent
    steps: list[StepResult] = []

    workspace_root, auto_workspace = _resolve_workspace(args.workspace_dir)
    package_roots: list[Path] = []
    package_root: Path | None = None
    success = False
    error = ""

    try:
        package_roots = _run_chain(steps=steps, scripts_dir=scripts_dir, workspace_root=workspace_root, feature=args.feature)
        package_root = package_roots[-1] if package_roots else None
        success = True
    except Exception as exc:  # noqa: BLE001
        error = str(exc)

    summary = {
        "script": "run_regression_chain",
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "feature": args.feature,
        "workspace_root": str(workspace_root),
        "workspace_source": "temp" if auto_workspace else "explicit",
        "package_root": str(package_root) if package_root else "",
        "package_roots": [str(p) for p in (package_roots or [])],
        "scenarios": [{"id": sid, "integration_profile": ip, "plan_topology": topo} for sid, ip, topo in SCENARIOS],
        "cleanup_requested": bool(args.cleanup),
        "cleanup_performed": False,
        "success": success,
        "error": error,
        "steps": [asdict(step) for step in steps],
    }
    if success and args.cleanup:
        shutil.rmtree(workspace_root, ignore_errors=True)
        summary["cleanup_performed"] = True

    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0 if success else 1


if __name__ == "__main__":
    raise SystemExit(main())
