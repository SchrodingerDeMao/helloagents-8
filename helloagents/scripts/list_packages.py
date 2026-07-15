#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Sequence, Tuple

sys.dont_write_bytecode = True

from utils import (  # noqa: E402
    configure_utf8_io,
    enabled_modules_from_manifest_meta,
    parse_manifest_meta,
    read_text,
)


_PACKAGE_NAME_RE = re.compile(r"^(?P<ts>\d{12})_(?P<slug>.+)$")
_DONE_STATES = {"DONE", "SKIPPED"}


def _parse_package_name(name: str) -> Tuple[str, str]:
    m = _PACKAGE_NAME_RE.match(name or "")
    if not m:
        return "", name
    ts = m.group("ts")
    feature = (m.group("slug") or "").replace("-", " ").strip()
    return ts, feature or name


def _read_manifest_meta(package_root: Path) -> Dict[str, str]:
    manifest = package_root / "manifest.md"
    if not manifest.exists():
        return {}
    return parse_manifest_meta(read_text(manifest))


def _read_ledger_progress(ledger_path: Path) -> Tuple[int, int]:
    if not ledger_path.exists():
        return 0, 0
    done = 0
    total = 0
    with ledger_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            total += 1
            state = (row.get("state") or "").strip().upper()
            if state in _DONE_STATES:
                done += 1
    return done, total


def _modules_in_manifest_order(meta: Dict[str, str], enabled_modules: Sequence[str]) -> List[str]:
    raw = (meta.get("enabled_task_modules") or "").strip()
    if not raw or raw == "auto":
        return list(enabled_modules)
    requested = [m.strip() for m in raw.split(",") if m.strip()]
    ordered = [m for m in requested if m in enabled_modules]
    extra = [m for m in enabled_modules if m not in ordered]
    return ordered + extra


@dataclass(frozen=True)
class PackageInfo:
    name: str
    path: Path
    timestamp: str
    feature: str
    delivery_intent: str
    prototype_mode: str
    execution_master: str
    enabled_task_modules: str
    done: int
    total: int

    def as_dict(self) -> Dict[str, object]:
        return {
            "name": self.name,
            "path": str(self.path).replace("\\", "/"),
            "timestamp": self.timestamp,
            "feature": self.feature,
            "delivery_intent": self.delivery_intent,
            "prototype_mode": self.prototype_mode,
            "execution_master": self.execution_master,
            "enabled_task_modules": self.enabled_task_modules,
            "progress": {"done": self.done, "total": self.total},
        }


def _summarize_package(package_root: Path) -> PackageInfo:
    timestamp, feature = _parse_package_name(package_root.name)
    meta = _read_manifest_meta(package_root)

    delivery_intent = (meta.get("delivery_intent") or "FULLSTACK").strip()
    prototype_mode = (meta.get("prototype_mode") or "FRONTEND_AS_PROTOTYPE").strip()
    execution_master = (meta.get("execution_master") or "LEDGER_MASTER").strip()
    enabled_task_modules = (meta.get("enabled_task_modules") or "").strip()

    done = 0
    total = 0
    try:
        enabled_modules = enabled_modules_from_manifest_meta(meta)
        ordered = _modules_in_manifest_order(meta, sorted(enabled_modules))
    except ValueError:
        ordered = []

    for module in ordered:
        ledger_path = package_root / "ledgers" / module / "ledger.csv"
        done_in_ledger, total_in_ledger = _read_ledger_progress(ledger_path)
        done += done_in_ledger
        total += total_in_ledger

    return PackageInfo(
        name=package_root.name,
        path=package_root,
        timestamp=timestamp,
        feature=feature,
        delivery_intent=delivery_intent,
        prototype_mode=prototype_mode,
        execution_master=execution_master,
        enabled_task_modules=enabled_task_modules,
        done=done,
        total=total,
    )


def _scan_plan_packages(project_root: Path) -> List[PackageInfo]:
    plan_root = project_root / "helloagents" / "plan"
    if not plan_root.exists():
        return []
    packages = [p for p in plan_root.iterdir() if p.is_dir() and not p.name.startswith(".")]
    packages.sort(key=lambda p: p.name, reverse=True)
    return [_summarize_package(p) for p in packages]


def _scan_history_packages(project_root: Path) -> List[PackageInfo]:
    history_root = project_root / "helloagents" / "history"
    if not history_root.exists():
        return []
    packages: List[Path] = []
    for month_dir in sorted([p for p in history_root.iterdir() if p.is_dir()], key=lambda p: p.name, reverse=True):
        for pkg in sorted([p for p in month_dir.iterdir() if p.is_dir()], key=lambda p: p.name, reverse=True):
            if pkg.name.startswith("."):
                continue
            packages.append(pkg)
    return [_summarize_package(p) for p in packages]


def _print_table(title: str, items: Sequence[PackageInfo], limit: int) -> None:
    print(f"\n{title}（{len(items)} 个）")
    if not items:
        return
    print("-" * 110)
    print(f"{'#':<3} {'progress':<9} {'intent':<13} {'prototype':<22} {'name':<40}")
    print("-" * 110)
    for idx, item in enumerate(items[:limit], 1):
        progress = f"{item.done}/{item.total}" if item.total else "[?]"
        print(f"{idx:<3} {progress:<9} {item.delivery_intent:<13} {item.prototype_mode:<22} {item.name:<40}")
    print("-" * 110)


def main() -> int:
    configure_utf8_io()
    parser = argparse.ArgumentParser(description="列出 HelloAgents v9 方案包（plan/ + 可选 history/）")
    parser.add_argument("--path", default=".", help="项目根目录（默认当前目录）")
    parser.add_argument("--history", action="store_true", help="同时列出 helloagents/history 下的归档包")
    parser.add_argument("--format", choices=["table", "json"], default="table")
    parser.add_argument("--limit", type=int, default=20, help="table 输出最多展示条数（默认 20）")
    args = parser.parse_args()

    project_root = Path(args.path).resolve()
    plan_items = _scan_plan_packages(project_root)
    history_items = _scan_history_packages(project_root) if args.history else []

    if args.format == "json":
        payload = {
            "plan": [p.as_dict() for p in plan_items],
            "history": [p.as_dict() for p in history_items] if args.history else [],
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0

    _print_table("📦 helloagents/plan", plan_items, args.limit)
    if args.history:
        _print_table("📁 helloagents/history", history_items, args.limit)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
