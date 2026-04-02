#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
列出 HelloAgents_v8 方案包（v1 + v2）

Usage:
    python list_packages.py [--path <base-path>] [--history] [--format <table|json>]
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True

sys.path.insert(0, str(Path(__file__).parent))
from utils import (  # noqa: E402
    get_history_path,
    get_package_summary,
    get_plan_path,
    get_workspace_path,
    list_packages,
    parse_package_name,
    print_error,
    setup_encoding,
    validate_base_path,
)


def _count_v2_tasks(task_file: Path) -> int:
    if not task_file.exists():
        return 0
    text = task_file.read_text(encoding="utf-8")
    return len(re.findall(r"^###\s+", text, re.MULTILINE))


def _is_complete_v2(pkg_dir: Path) -> bool:
    required = [
        pkg_dir / "manifest.md",
        pkg_dir / "tracks",
        pkg_dir / "outputs",
        pkg_dir / "outputs" / "why.md",
        pkg_dir / "outputs" / "how.md",
        pkg_dir / "outputs" / "task.md",
    ]
    return all(p.exists() for p in required)


def _summary_v2(pkg_dir: Path) -> str:
    output_why = pkg_dir / "outputs" / "why.md"
    if output_why.exists():
        return get_package_summary(pkg_dir / "outputs")
    manifest = pkg_dir / "manifest.md"
    if manifest.exists():
        for line in manifest.read_text(encoding="utf-8").splitlines():
            raw = line.strip()
            if raw and not raw.startswith("#") and not raw.startswith(">"):
                return raw[:50] + ("..." if len(raw) > 50 else "")
    return "(无描述)"


def _scan_plan_v2(plan_v2_path: Path) -> list[dict]:
    items: list[dict] = []
    if not plan_v2_path.exists():
        return items

    for entry in sorted(plan_v2_path.iterdir(), reverse=True):
        if not entry.is_dir() or entry.name.startswith("."):
            continue
        parsed = parse_package_name(entry.name)
        timestamp = parsed[0] if parsed else ""
        feature = parsed[1] if parsed else entry.name
        items.append(
            {
                "name": entry.name,
                "timestamp": timestamp,
                "feature": feature,
                "plan_version": "v2",
                "complete": _is_complete_v2(entry),
                "task_count": _count_v2_tasks(entry / "outputs" / "task.md"),
                "path": entry,
                "summary": _summary_v2(entry),
            }
        )
    return items


def _scan_history(history_root: Path) -> list[dict]:
    out: list[dict] = []
    if not history_root.exists():
        return out
    for month_dir in sorted(history_root.iterdir(), reverse=True):
        if not month_dir.is_dir() or month_dir.name.startswith("."):
            continue
        for pkg in sorted(month_dir.iterdir(), reverse=True):
            if not pkg.is_dir() or pkg.name.startswith("."):
                continue
            plan_version = "v2" if (pkg / "manifest.md").exists() and (pkg / "outputs").is_dir() else "v1"
            if plan_version == "v2":
                task_count = _count_v2_tasks(pkg / "outputs" / "task.md")
                complete = _is_complete_v2(pkg)
                summary = _summary_v2(pkg)
            else:
                task_count = 0
                task_file = pkg / "task.md"
                if task_file.exists():
                    task_count = len(re.findall(r"^[-*]\s*\[[ √X?\-]\]", task_file.read_text(encoding="utf-8"), re.MULTILINE))
                complete = all((pkg / f).exists() for f in ("why.md", "how.md", "task.md"))
                summary = get_package_summary(pkg)

            parsed = parse_package_name(pkg.name)
            timestamp = parsed[0] if parsed else ""
            feature = parsed[1] if parsed else pkg.name
            out.append(
                {
                    "name": pkg.name,
                    "timestamp": timestamp,
                    "feature": feature,
                    "plan_version": plan_version,
                    "complete": complete,
                    "task_count": task_count,
                    "path": pkg,
                    "summary": summary,
                    "month": month_dir.name,
                }
            )
    return out


def _print_table(packages: list[dict], title: str) -> None:
    if not packages:
        print(f"{title}: 空（无方案包）")
        return
    print(f"\n{title} ({len(packages)} 个):")
    print("-" * 110)
    print(f"{'序号':<4} {'版本':<4} {'名称':<30} {'任务':<6} {'状态':<8} {'摘要':<45}")
    print("-" * 110)
    for i, pkg in enumerate(packages, 1):
        status = "✅完整" if pkg["complete"] else "⚠️不完整"
        version = pkg.get("plan_version", "v1")
        print(f"{i:<4} {version:<4} {pkg['name']:<30} {pkg['task_count']:<6} {status:<8} {pkg['summary']:<45}")
    print("-" * 110)


def main() -> None:
    setup_encoding()
    try:
        parser = argparse.ArgumentParser(description="列出 HelloAgents_v8 方案包（v1 + v2）")
        parser.add_argument("--path", default=None, help="项目根目录 (默认: 当前目录)")
        parser.add_argument("--history", "--archive", action="store_true", help="同时列出 history/ 中的方案包")
        parser.add_argument("--format", choices=["table", "json"], default="table", help="输出格式: table 或 json")
        args = parser.parse_args()

        root = validate_base_path(args.path)

        plan_v1 = list_packages(get_plan_path(str(root)))
        for item in plan_v1:
            item["plan_version"] = "v1"
            try:
                item["summary"] = get_package_summary(item["path"])
            except Exception:
                item["summary"] = "(读取失败)"

        plan_v2 = _scan_plan_v2(get_workspace_path(str(root)) / "plan_v2")

        if args.format == "json":
            payload = {
                "plan_v1": [{**p, "path": str(p["path"])} for p in plan_v1],
                "plan_v2": [{**p, "path": str(p["path"])} for p in plan_v2],
            }
            if args.history:
                payload["history"] = [{**p, "path": str(p["path"])} for p in _scan_history(get_history_path(str(root)))]
            print(json.dumps(payload, ensure_ascii=False, indent=2))
            return

        _print_table(plan_v1, "📦 plan/ 方案包（v1）")
        _print_table(plan_v2, "📦 plan_v2/ 方案包（v2）")
        if args.history:
            _print_table(_scan_history(get_history_path(str(root))), "📁 history/ 归档方案包")
    except KeyboardInterrupt:
        print("\n操作已取消", file=sys.stderr)
        raise SystemExit(130)
    except PermissionError as exc:
        print_error(f"权限不足 - {exc}")
        raise SystemExit(1)
    except Exception as exc:
        print_error(str(exc))
        raise SystemExit(1)


if __name__ == "__main__":
    main()
