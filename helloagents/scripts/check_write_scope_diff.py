#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from __future__ import annotations

import argparse
import csv
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Set, Tuple

sys.dont_write_bytecode = True

from utils import configure_utf8_io, resolve_package_path, to_rel_posix


PLACEHOLDERS = {"", "[?]", "TBD"}
RESERVED_META_PATHS = {
    "manifest.md",
    "outputs/task.md",
    "tracks/acceptance/release-gate.md",
    "ledgers/index.md",
}


def _run_git(args: List[str], cwd: Path) -> str:
    proc = subprocess.run(
        ["git", *args],
        cwd=str(cwd),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if proc.returncode != 0:
        stdout = (proc.stdout or "").strip()
        stderr = (proc.stderr or "").strip()
        detail = "\n".join(
            [
                "git 命令执行失败：",
                f"  cmd: git {' '.join(args)}",
                f"  cwd: {to_rel_posix(cwd)}",
                "---- stdout ----",
                stdout,
                "---- stderr ----",
                stderr,
            ]
        ).strip()
        raise SystemExit(detail)
    # 不要对 stdout 做 strip()：git status --porcelain 的首行可能以空格开头，
    # strip 会破坏对齐，导致路径被截断（例如 "Orchestrator/..." 误变成 "rchestrator/...")。
    return (proc.stdout or "").rstrip("\n")


def _git_root(project_root: Path) -> Path:
    text = _run_git(["rev-parse", "--show-toplevel"], cwd=project_root)
    root = Path(text.strip()).resolve()
    if not root.exists():
        raise SystemExit(f"git 根目录不存在：{root}")
    return root


def _parse_status_porcelain_line(line: str) -> str:
    raw = (line or "").rstrip("\n")
    if len(raw) < 4:
        return ""
    path_part = raw[3:].strip()
    if " -> " in path_part:
        path_part = path_part.split(" -> ", 1)[1].strip()
    return path_part


def _changed_paths(repo_root: Path) -> Set[str]:
    changed: Set[str] = set()

    for text in (
        _run_git(["diff", "--name-only"], cwd=repo_root),
        _run_git(["diff", "--name-only", "--cached"], cwd=repo_root),
    ):
        for line in (text or "").splitlines():
            p = line.strip().replace("\\", "/")
            if p:
                changed.add(p)

    status = _run_git(["status", "--porcelain"], cwd=repo_root)
    for line in (status or "").splitlines():
        p = _parse_status_porcelain_line(line).replace("\\", "/")
        if p:
            changed.add(p)

    return changed


def _first_non_empty(rows: List[Dict[str, str]], key: str) -> str:
    for row in rows:
        value = (row.get(key) or "").strip()
        if value:
            return value
    return ""


def _read_ledger_meta(ledger_path: Path) -> Tuple[str, str, str, List[str]]:
    if not ledger_path.exists():
        raise SystemExit(f"未找到台账：{ledger_path}")

    with ledger_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        fieldnames = set((reader.fieldnames or []))
        required = {"ledger_id", "lane", "write_scope", "task_node_id", "task_id", "state"}
        missing = sorted([c for c in required if c not in fieldnames])
        if missing:
            cols = ", ".join(missing)
            raise SystemExit(f"台账缺少列：{cols}（{ledger_path.name}）")
        rows = [dict(r) for r in reader]

    ledger_id = _first_non_empty(rows, "ledger_id")
    lane = _first_non_empty(rows, "lane")
    write_scope = _first_non_empty(rows, "write_scope")
    warnings: List[str] = []
    if not ledger_id:
        warnings.append("[!] ledger_id 为空（建议先运行 validate_package.py）")
    if not lane:
        warnings.append("[!] lane 为空（建议先运行 validate_package.py）")
    return ledger_id, lane, write_scope, warnings


def _split_write_scope(value: str) -> List[str]:
    items = [p.strip().replace("\\", "/") for p in (value or "").split("|")]
    return [p for p in items if p]


def _is_in_scope(path: str, scope_items: List[str]) -> bool:
    p = (path or "").replace("\\", "/").strip()
    if not p:
        return False
    for item in scope_items:
        if not item:
            continue
        if item.endswith("/") and p.startswith(item):
            return True
        if not item.endswith("/") and p == item:
            return True
    return False


def main() -> int:
    configure_utf8_io()
    parser = argparse.ArgumentParser(
        description="检查当前 git diff 是否越过 write_scope（以某一本 ledger.csv 为主源）"
    )
    parser.add_argument("package", nargs="?", help="方案包目录或方案包名（不传则默认最新）")
    parser.add_argument("--path", default=".", help="项目根目录（默认当前目录）")
    parser.add_argument(
        "--ledger",
        required=True,
        help="ledger_id（如 backend/implementation）或 ledger 相对路径（如 ledgers/backend/implementation/ledger.csv）",
    )
    args = parser.parse_args()

    project_root = Path(args.path).resolve()
    repo_root = _git_root(project_root)
    package_root = resolve_package_path(project_root, args.package)

    try:
        package_prefix = to_rel_posix(package_root.relative_to(repo_root))
    except Exception as e:
        raise SystemExit(f"方案包不在 git 仓库内：package={package_root} repo={repo_root} err={e}")

    raw_ledger = (args.ledger or "").strip().replace("\\", "/")
    if raw_ledger.endswith(".csv"):
        ledger_rel = raw_ledger
    else:
        ledger_rel = f"ledgers/{raw_ledger}/ledger.csv"
    ledger_path = (package_root / ledger_rel).resolve()
    ledger_id, lane, write_scope, ledger_warnings = _read_ledger_meta(ledger_path)
    for w in ledger_warnings:
        print(w)

    if (write_scope or "").strip() in PLACEHOLDERS:
        print(
            '[X] write_scope 仍为占位符：请先填写并运行：python "<path-to-skill>/scripts/validate_package.py" <package> --path "<project-root>" --require-executable'
        )
        return 1

    scope_items = _split_write_scope(write_scope)
    if not scope_items:
        print(
            '[X] write_scope 为空：请先填写并运行：python "<path-to-skill>/scripts/validate_package.py" <package> --path "<project-root>" --require-executable'
        )
        return 1

    changed = sorted(_changed_paths(repo_root))
    if not changed:
        print("[OK] 无 git diff，未发现越界写入")
        return 0

    ledger_repo_rel = to_rel_posix(ledger_path.relative_to(repo_root))
    out_of_scope: List[str] = []
    reserved_violations: List[str] = []

    for rel in changed:
        if rel == ledger_repo_rel:
            continue
        if rel.startswith(package_prefix + "/"):
            inside = rel[len(package_prefix) + 1 :]
            if lane != "meta" and inside in RESERVED_META_PATHS:
                reserved_violations.append(rel)
        if not _is_in_scope(rel, scope_items):
            out_of_scope.append(rel)

    if reserved_violations:
        print("[X] 非 meta 台账越权修改保留文件（只允许主控会话写）：")
        for p in sorted(set(reserved_violations)):
            print(f"  - {p}")

    if out_of_scope:
        print("[X] write_scope 越界：以下文件不在当前台账 write_scope 内：")
        print(f"  - ledger: {ledger_repo_rel} (ledger_id={ledger_id or '[?]'}, lane={lane or '[?]'})")
        print(f"  - write_scope: {write_scope}")
        for p in sorted(set(out_of_scope)):
            print(f"  - {p}")
        return 1

    print("[OK] write_scope 检查通过")
    print(f"  - ledger: {ledger_repo_rel} (ledger_id={ledger_id or '[?]'}, lane={lane or '[?]'})")
    print(f"  - changed_files: {len(changed)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

