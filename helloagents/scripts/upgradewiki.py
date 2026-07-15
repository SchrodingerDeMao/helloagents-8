#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
HelloAgents（v9）知识库工具（纯文件操作）

本脚本仅负责文件系统操作，不做任何内容分析和转换。
内容分析与“同步哪些内容”由人或 AI 依据项目真相源完成。

Usage:
    python -X utf8 "<path-to-skill>/scripts/upgradewiki.py" --scan [--path "<project-root>"]
    python -X utf8 "<path-to-skill>/scripts/upgradewiki.py" --init [--path "<project-root>"]
    python -X utf8 "<path-to-skill>/scripts/upgradewiki.py" --backup [--path "<project-root>"]
    python -X utf8 "<path-to-skill>/scripts/upgradewiki.py" --write "<json-file>" [--path "<project-root>"]

Examples:
    python -X utf8 "<path-to-skill>/scripts/upgradewiki.py" --scan --path "<project-root>"
    python -X utf8 "<path-to-skill>/scripts/upgradewiki.py" --init --path "<project-root>"
    python -X utf8 "<path-to-skill>/scripts/upgradewiki.py" --backup --path "<project-root>"
    python -X utf8 "<path-to-skill>/scripts/upgradewiki.py" --write "plan.json" --path "<project-root>"
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from datetime import datetime
from pathlib import Path
from typing import Dict, List

sys.dont_write_bytecode = True

from utils import configure_utf8_io


# v9 知识库目录结构（兼容旧目录：plan_v2 仅作为可选兼容目录，不影响 v9 主链路）
KB_DIRECTORIES: List[str] = [
    "wiki",
    "wiki/modules",
    "wiki/memories",
    "plan",
    "plan_v2",
    "history",
]

TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "helloagents-templates"

# `--init` 最小文件集（只创建缺失文件，不覆盖已有文件）
INIT_TEMPLATE_FILES: Dict[str, str] = {
    "CHANGELOG.md": "changelog-template.md",
    "project.md": "project-template.md",
    "wiki/overview.md": "wiki-overview-template.md",
    "wiki/arch.md": "wiki-arch-template.md",
    "wiki/api.md": "wiki-api-template.md",
    "wiki/data.md": "wiki-data-template.md",
    "wiki/memories/index.md": "wiki-memories-index-template.md",
    "history/index.md": "history-index-template.md",
}


def _project_root(raw: str | None) -> Path:
    return Path(raw or ".").resolve()


def _workspace_root(project_root: Path) -> Path:
    return project_root / "helloagents"


def scan_workspace(workspace: Path) -> Dict:
    """扫描知识库目录，返回文件列表（不做任何内容分析）。"""
    result = {
        "workspace": str(workspace),
        "exists": workspace.exists(),
        "files": [],
        "structure": {"directories": [], "root_files": []},
    }

    if not workspace.exists():
        return result

    for item in sorted(workspace.rglob("*")):
        if item.name.startswith("."):
            continue
        rel_path = item.relative_to(workspace)
        info = {"path": str(rel_path).replace("\\", "/"), "type": "directory" if item.is_dir() else "file"}
        if item.is_file():
            info["size"] = item.stat().st_size
        result["files"].append(info)

    for item in workspace.iterdir():
        if item.name.startswith("."):
            continue
        if item.is_dir():
            result["structure"]["directories"].append(item.name)
        else:
            result["structure"]["root_files"].append(item.name)

    return result


def init_files_from_templates(workspace: Path) -> Dict:
    """基于 helloagents-templates/ 生成 `--init` 所需的最小文件集（不覆盖已有文件）。"""
    result = {"created_files": [], "existed_files": []}

    for rel_target, template_name in INIT_TEMPLATE_FILES.items():
        target = workspace / rel_target
        if target.exists():
            result["existed_files"].append(rel_target)
            continue

        template_path = TEMPLATES_DIR / template_name
        if not template_path.exists():
            raise FileNotFoundError(f"模板文件不存在: {template_path}")

        content = template_path.read_text(encoding="utf-8").rstrip() + "\n"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        result["created_files"].append(rel_target)

    return result


def init_structure(workspace: Path) -> Dict:
    """创建标准目录结构，并生成最小文件集（不覆盖已有文件）。"""
    result = {"created": [], "existed": [], "created_files": [], "existed_files": [], "error": None}

    if not workspace.exists():
        workspace.mkdir(parents=True)
        result["created"].append(str(workspace))
    else:
        result["existed"].append(str(workspace))

    for dir_name in KB_DIRECTORIES:
        dir_path = workspace / dir_name
        if not dir_path.exists():
            dir_path.mkdir(parents=True, exist_ok=True)
            result["created"].append(dir_name)
        else:
            result["existed"].append(dir_name)

    try:
        file_result = init_files_from_templates(workspace)
        result.update(file_result)
    except Exception as exc:  # noqa: BLE001
        result["error"] = str(exc)

    return result


def create_backup(workspace: Path) -> Dict:
    """备份现有知识库目录。"""
    result = {"success": False, "backup_path": None, "error": None}

    if not workspace.exists():
        result["error"] = f"知识库目录不存在: {workspace}"
        return result

    timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
    base_backup_path = workspace.parent / f"helloagents_backup_{timestamp}"

    backup_path = base_backup_path
    counter = 1
    while backup_path.exists():
        backup_path = workspace.parent / f"helloagents_backup_{timestamp}_{counter}"
        counter += 1

    try:
        shutil.copytree(workspace, backup_path)
        result["success"] = True
        result["backup_path"] = str(backup_path)
    except Exception as exc:  # noqa: BLE001
        result["error"] = str(exc)

    return result


def write_files(workspace: Path, plan_file: Path) -> Dict:
    """按 JSON 计划写入文件（由人或 AI 生成写入计划）。"""
    if not plan_file.exists():
        return {"success": False, "executed": [], "errors": [f"计划文件不存在: {plan_file}"]}
    try:
        plan = json.loads(plan_file.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return {"success": False, "executed": [], "errors": [f"JSON解析错误: {exc}"]}

    result = {"success": True, "executed": [], "errors": []}
    for op in plan.get("operations", []):
        action = op.get("action")
        try:
            if action == "write":
                file_path = workspace / op["path"]
                file_path.parent.mkdir(parents=True, exist_ok=True)
                file_path.write_text(op["content"], encoding="utf-8")
                result["executed"].append(f"write: {op['path']}")
            elif action == "rename":
                from_path = workspace / op["from"]
                to_path = workspace / op["to"]
                if not from_path.exists():
                    result["errors"].append(f"源文件不存在: {op['from']}")
                    continue
                to_path.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(from_path), str(to_path))
                result["executed"].append(f"rename: {op['from']} → {op['to']}")
            elif action == "delete":
                file_path = workspace / op["path"]
                if file_path.exists():
                    shutil.rmtree(file_path) if file_path.is_dir() else file_path.unlink()
                    result["executed"].append(f"delete: {op['path']}")
            elif action == "mkdir":
                (workspace / op["path"]).mkdir(parents=True, exist_ok=True)
                result["executed"].append(f"mkdir: {op['path']}")
            else:
                result["errors"].append(f"未知操作: {action}")
        except Exception as exc:  # noqa: BLE001
            result["errors"].append(f"{action} {op.get('path', '')}: {exc}")

    result["success"] = not result["errors"]
    return result


def main() -> int:
    configure_utf8_io()
    parser = argparse.ArgumentParser(description="HelloAgents v9 知识库工具（纯文件操作）")

    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--scan", action="store_true", help="扫描知识库目录，返回文件列表（JSON）")
    group.add_argument("--init", action="store_true", help="创建标准目录结构与最小文件集（基于 helloagents-templates/）")
    group.add_argument("--backup", action="store_true", help="备份现有知识库")
    group.add_argument("--write", metavar="JSON_FILE", help="按计划写入文件（JSON格式的操作计划）")

    parser.add_argument("--path", default=None, help="项目根目录（默认: 当前目录）")
    args = parser.parse_args()

    project_root = _project_root(args.path)
    if not project_root.exists():
        print(json.dumps({"error": f"项目根目录不存在: {project_root}"}, ensure_ascii=False))
        return 1

    workspace = _workspace_root(project_root)

    if args.scan:
        print(json.dumps(scan_workspace(workspace), ensure_ascii=False, indent=2))
        return 0

    if args.init:
        result = init_structure(workspace)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0 if not result.get("error") else 1

    if args.backup:
        result = create_backup(workspace)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0 if result.get("success") else 1

    if args.write:
        plan_file = Path(args.write).resolve()
        result = write_files(workspace, plan_file)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0 if result.get("success") else 1

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
