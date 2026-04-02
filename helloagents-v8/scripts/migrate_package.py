#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
迁移 HelloAgents_v8 方案包到 history/（支持 v1 + v2，带强安全门禁）

关键门禁：
- 默认必须显式 `--yes` 才允许写操作（未带则拒绝）
- 支持并默认开启 `--backup`
- 支持 `--dry-run` 预览
- 路径安全：规范化、仓库内限制、拒绝 `..`、拒绝 symlink/junction 越界
- 单实例互斥锁
- 两阶段迁移（prepare/apply）+ phase journal + fencing token
- 支持 `--resume` / `--rollback`
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import os
import re
import shutil
import subprocess
import sys
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

sys.dont_write_bytecode = True

sys.path.insert(0, str(Path(__file__).parent))
from utils import (  # noqa: E402
    ExecutionReport,
    get_history_path,
    get_plan_path,
    get_template_loader,
    get_workspace_path,
    parse_package_name,
    script_error_handler,
    setup_encoding,
    validate_base_path,
)

HISTORY_INDEX_TEMPLATE = "history-index-template.md"
LOCK_FILE = ".migrate.lock"
JOURNAL_DIR = ".migrate_journal"
BACKUP_DIR = "migrate_backups"
ALLOWED_STATUS = {"completed", "skipped"}


def _resolved_existing_or_parent(path: Path) -> Path:
    if path.exists():
        return Path(os.path.realpath(path))
    parent = path.parent
    if parent.exists():
        return Path(os.path.realpath(parent)) / path.name
    return Path(os.path.realpath(path))


def _assert_safe_path(repo_root: Path, path: Path, *, allow_missing: bool = False, reject_dotdot: bool = True) -> Path:
    raw = path
    if not raw.is_absolute():
        raw = (repo_root / raw).resolve(strict=False)

    if reject_dotdot and ".." in Path(str(path)).parts:
        raise ValueError(f"检测到非法路径段 '..'：{path}")

    if raw.exists():
        resolved = raw.resolve(strict=True)
    else:
        if not allow_missing:
            raise FileNotFoundError(f"路径不存在: {raw}")
        resolved = raw.resolve(strict=False)

    repo_real = repo_root.resolve(strict=True)
    if not (resolved == repo_real or repo_real in resolved.parents):
        raise ValueError(f"路径越界（不在仓库内）: {resolved}")

    real_path = _resolved_existing_or_parent(resolved)
    if not (real_path == repo_real or repo_real in real_path.parents):
        raise ValueError(f"检测到 symlink/junction 越界: {resolved} -> {real_path}")

    cur = resolved
    while cur != repo_real and cur.exists():
        if cur.is_symlink():
            raise ValueError(f"检测到 symlink 路径，拒绝操作: {cur}")
        cur = cur.parent
    return resolved


def _safe_rmtree(path: Path, repo_root: Path) -> None:
    safe = _assert_safe_path(repo_root, path)
    if safe == repo_root:
        raise ValueError("禁止删除仓库根目录")
    if safe.exists():
        shutil.rmtree(safe)


def _safe_move(src: Path, dst: Path, repo_root: Path) -> None:
    safe_src = _assert_safe_path(repo_root, src)
    safe_dst = _assert_safe_path(repo_root, dst, allow_missing=True)
    safe_dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(safe_src), str(safe_dst))


def _lock_file_path(repo_root: Path) -> Path:
    return _assert_safe_path(repo_root, get_workspace_path(str(repo_root)) / LOCK_FILE, allow_missing=True)


def _acquire_lock(repo_root: Path, fencing_token: str) -> Path:
    lock_path = _lock_file_path(repo_root)
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "fencing_token": fencing_token,
        "pid": os.getpid(),
        "created_at": datetime.now().isoformat(timespec="seconds"),
    }
    try:
        fd = os.open(str(lock_path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
    except FileExistsError:
        existing = ""
        try:
            existing = lock_path.read_text(encoding="utf-8").strip()
        except Exception:
            existing = "<无法读取锁文件>"
        raise RuntimeError(f"检测到进行中的 migrate（单实例互斥），锁文件: {lock_path}\n{existing}")
    return lock_path


def _release_lock(lock_path: Path) -> None:
    try:
        if lock_path.exists():
            lock_path.unlink()
    except Exception:
        pass


def _journal_dir(repo_root: Path) -> Path:
    jdir = _assert_safe_path(repo_root, get_workspace_path(str(repo_root)) / JOURNAL_DIR, allow_missing=True)
    jdir.mkdir(parents=True, exist_ok=True)
    return jdir


def _journal_file(repo_root: Path, plan_version: str, package_name: str) -> Path:
    name = f"{plan_version}_{package_name}.json"
    return _assert_safe_path(repo_root, _journal_dir(repo_root) / name, allow_missing=True)


def _load_journal(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise FileNotFoundError(f"未找到迁移事务日志: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def _save_journal(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def _run_git(repo_root: Path, args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(repo_root)] + args,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )


def _enforce_git_gate(repo_root: Path) -> dict[str, Any]:
    gate = {"enabled": False, "clean": None, "head_ok": None, "message": ""}
    if not (repo_root / ".git").exists():
        gate["message"] = "当前路径不是 git 仓库，跳过 git clean 门禁"
        return gate

    gate["enabled"] = True
    status = _run_git(repo_root, ["status", "--porcelain"])
    if status.returncode != 0:
        raise RuntimeError(f"git status 执行失败: {status.stderr.strip() or status.stdout.strip()}")
    if status.stdout.strip():
        raise RuntimeError("git 工作区非干净状态（dirty），按门禁禁止迁移写入")
    gate["clean"] = True

    head = _run_git(repo_root, ["rev-parse", "--verify", "HEAD"])
    if head.returncode != 0 or not head.stdout.strip():
        raise RuntimeError("未检测到有效提交（HEAD 不存在），请先提交或打 tag 后再迁移")
    gate["head_ok"] = True
    gate["head"] = head.stdout.strip()
    gate["message"] = "git clean + HEAD 校验通过"
    return gate


def _normalize_checkbox_char(char: str) -> str:
    if char in {" ", "√", "X", "-", "?"}:
        return char
    if char in {"x", "✔", "✅"}:
        return "√"
    if char in {"✗", "✘", "✖", "×"}:
        return "X"
    return "?"


def _update_task_status_markers(package_dir: Path, status: str, plan_version: str) -> Path | None:
    task_file = package_dir / "task.md" if plan_version == "v1" else package_dir / "outputs" / "task.md"
    if not task_file.exists():
        return None

    content = task_file.read_text(encoding="utf-8")
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    status_line = f"> **@status:** {status} | {timestamp}"
    lines = content.split("\n")
    status_pattern = r"^>\s*\*\*(?:@status|Status|状态):\*\*"
    found = False
    for i, line in enumerate(lines):
        if re.match(status_pattern, line):
            lines[i] = status_line
            found = True
            break
    if not found:
        insert_at = 0
        for i, raw in enumerate(lines):
            if raw.lstrip().startswith("#"):
                insert_at = i + 1
                if insert_at < len(lines) and lines[insert_at].strip() == "":
                    insert_at += 1
                break
        lines.insert(insert_at, status_line)
        lines.insert(insert_at + 1, "")

    checkbox_pattern = re.compile(r"^([-*]\s*)\[([^\]])\](\s+.*)$")
    updated: list[str] = []
    for raw in lines:
        m = checkbox_pattern.match(raw)
        if not m:
            updated.append(raw)
            continue
        prefix, current, suffix = m.group(1), _normalize_checkbox_char(m.group(2)), m.group(3)
        if status == "skipped":
            updated.append(f"{prefix}[-]{suffix}")
        elif status == "completed":
            updated.append(f"{prefix}[{'√' if current == ' ' else current}]{suffix}")
        else:
            updated.append(f"{prefix}[{current}]{suffix}")
    task_file.write_text("\n".join(updated).rstrip() + "\n", encoding="utf-8")
    return task_file


def _ensure_history_index(history_root: Path) -> Path:
    index_file = history_root / "index.md"
    if index_file.exists():
        return index_file
    loader = get_template_loader()
    tpl = loader.load(HISTORY_INDEX_TEMPLATE)
    if tpl is None:
        tpl = (
            "# 变更历史索引\n\n"
            "## 索引\n\n"
            "| 时间戳 | 功能名称 | 类型 | 状态 | 方案包路径 |\n"
            "|--------|----------|------|------|------------|\n"
        )
    index_file.parent.mkdir(parents=True, exist_ok=True)
    index_file.write_text(tpl.rstrip() + "\n", encoding="utf-8")
    return index_file


def _update_history_index(history_root: Path, package_name: str, status: str, target_rel: str, plan_version: str) -> None:
    index_file = _ensure_history_index(history_root)
    content = index_file.read_text(encoding="utf-8")
    lines = content.split("\n")

    parsed = parse_package_name(package_name)
    if parsed:
        timestamp, feature = parsed
    else:
        timestamp = datetime.now().strftime("%Y%m%d%H%M")
        feature = package_name

    status_cell = "✅已完成" if status == "completed" else "[-]未执行"
    ptype = "v2" if plan_version == "v2" else "v1"
    row = f"| {timestamp} | {feature} | {ptype} | {status_cell} | {target_rel} |"

    insert_pos = None
    for i, line in enumerate(lines):
        if line.startswith("|") and "---" in line:
            insert_pos = i + 1
            break
    if insert_pos is None:
        lines.extend(["", "| 时间戳 | 功能名称 | 类型 | 状态 | 方案包路径 |", "|--------|----------|------|------|------------|"])
        insert_pos = len(lines)
    lines.insert(insert_pos, row)
    index_file.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")


def _rewrite_refs_path_value(value: str, source_prefix: str, target_prefix: str) -> tuple[str, int]:
    if not value:
        return value, 0
    normalized = str(value).replace("\\", "/")
    rewritten, replaced = re.subn(re.escape(source_prefix), target_prefix, normalized)
    return rewritten, replaced


def _collect_csv_changes(repo_root: Path, source_prefix: str, target_prefix: str) -> dict[str, Any]:
    issues_root = _assert_safe_path(repo_root, repo_root / "issues", allow_missing=True)
    stats: dict[str, Any] = {
        "issues_root": str(issues_root),
        "scanned_files": 0,
        "changed_files": 0,
        "rows_changed": 0,
        "replacements": 0,
        "files": [],
    }
    if not issues_root.exists():
        return stats

    for csv_path in sorted(issues_root.rglob("*.csv")):
        if not csv_path.is_file():
            continue
        safe_csv = _assert_safe_path(repo_root, csv_path)
        stats["scanned_files"] += 1

        raw = safe_csv.read_bytes()
        has_bom = raw.startswith(b"\xef\xbb\xbf")
        text = raw.decode("utf-8-sig")
        reader = csv.DictReader(io.StringIO(text))
        fieldnames = reader.fieldnames or []
        if "refs" not in fieldnames:
            continue
        rows = list(reader)
        if not rows:
            continue

        changed_rows = 0
        replacements = 0
        for row in rows:
            rewritten, replaced = _rewrite_refs_path_value(row.get("refs", ""), source_prefix, target_prefix)
            if replaced > 0:
                row["refs"] = rewritten
                changed_rows += 1
                replacements += replaced

        if replacements == 0:
            continue

        stats["changed_files"] += 1
        stats["rows_changed"] += changed_rows
        stats["replacements"] += replacements
        stats["files"].append(
            {
                "path": str(safe_csv),
                "has_bom": has_bom,
                "fieldnames": fieldnames,
                "rows": rows,
                "rows_changed": changed_rows,
                "replacements": replacements,
            }
        )
    return stats


def _build_plan(repo_root: Path, package_arg: str, plan_version: str) -> dict[str, Any]:
    if not package_arg:
        raise ValueError("缺少方案包名称或路径")

    plan_v1_root = _assert_safe_path(repo_root, get_plan_path(str(repo_root)), allow_missing=True)
    plan_v2_root = _assert_safe_path(repo_root, get_workspace_path(str(repo_root)) / "plan_v2", allow_missing=True)

    package_path: Path | None = None
    if Path(package_arg).is_absolute() or "/" in package_arg or "\\" in package_arg:
        candidate = _assert_safe_path(repo_root, Path(package_arg), allow_missing=False)
        if candidate.is_dir():
            package_path = candidate
    else:
        cands: list[Path] = []
        if plan_version in {"auto", "v1"}:
            cands.append(plan_v1_root / package_arg)
        if plan_version in {"auto", "v2"}:
            cands.append(plan_v2_root / package_arg)
        exists = [p for p in cands if p.exists() and p.is_dir()]
        if len(exists) > 1:
            raise ValueError(f"在 plan/ 与 plan_v2/ 同时找到包 `{package_arg}`，请显式指定 --plan-version")
        if exists:
            package_path = _assert_safe_path(repo_root, exists[0], allow_missing=False)

    if package_path is None or not package_path.exists():
        raise FileNotFoundError(f"方案包不存在: {package_arg}")

    if (package_path / "manifest.md").exists() and (package_path / "outputs").is_dir():
        detected = "v2"
        source_prefix = f"helloagents/plan_v2/{package_path.name}/"
    else:
        detected = "v1"
        source_prefix = f"helloagents/plan/{package_path.name}/"

    if plan_version != "auto" and detected != plan_version:
        raise ValueError(f"方案包版本不匹配：期望 {plan_version}，实际 {detected}")

    package_name = package_path.name
    parsed = parse_package_name(package_name)
    ym = f"{parsed[0][:4]}-{parsed[0][4:6]}" if parsed else datetime.now().strftime("%Y-%m")

    target_name = package_name if detected == "v1" else f"v2_{package_name}"
    history_root = _assert_safe_path(repo_root, get_history_path(str(repo_root)), allow_missing=True)
    target_path = _assert_safe_path(repo_root, history_root / ym / target_name, allow_missing=True)
    target_rel = str(target_path.relative_to(repo_root)).replace("\\", "/")
    target_prefix = f"helloagents/history/{ym}/{target_name}/"

    csv_changes = _collect_csv_changes(repo_root, source_prefix, target_prefix)
    return {
        "package_name": package_name,
        "plan_version": detected,
        "source_path": str(package_path),
        "target_path": str(target_path),
        "target_rel": target_rel,
        "history_root": str(history_root),
        "ym": ym,
        "target_name": target_name,
        "source_prefix": source_prefix,
        "target_prefix": target_prefix,
        "csv_changes": csv_changes,
    }


def _copy_file(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)


def _backup_prepare(repo_root: Path, plan: dict[str, Any], backup_root: Path) -> dict[str, Any]:
    source_path = _assert_safe_path(repo_root, Path(plan["source_path"]))
    target_path = _assert_safe_path(repo_root, Path(plan["target_path"]), allow_missing=True)

    manifest: dict[str, Any] = {
        "backup_root": str(backup_root),
        "source_snapshot": "",
        "target_before": "",
        "issues_files": [],
    }
    backup_root.mkdir(parents=True, exist_ok=True)

    source_snapshot = backup_root / "source_snapshot"
    shutil.copytree(source_path, source_snapshot, dirs_exist_ok=True)
    manifest["source_snapshot"] = str(source_snapshot)

    if target_path.exists():
        target_before = backup_root / "target_before"
        shutil.copytree(target_path, target_before, dirs_exist_ok=True)
        manifest["target_before"] = str(target_before)

    issues_backup_root = backup_root / "issues"
    for item in plan["csv_changes"]["files"]:
        src = _assert_safe_path(repo_root, Path(item["path"]))
        rel = src.relative_to(repo_root)
        dst = issues_backup_root / rel
        _copy_file(src, dst)
        manifest["issues_files"].append(str(dst))

    backup_manifest = backup_root / "backup_manifest.json"
    backup_manifest.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return manifest


def _rewrite_csv_files(repo_root: Path, plan: dict[str, Any]) -> dict[str, Any]:
    stats = {
        "changed_files": 0,
        "rows_changed": 0,
        "replacements": 0,
        "paths": [],
    }
    for item in plan["csv_changes"]["files"]:
        csv_path = _assert_safe_path(repo_root, Path(item["path"]))
        fieldnames = item["fieldnames"]
        rows = item["rows"]
        has_bom = bool(item["has_bom"])
        output = io.StringIO(newline="")
        writer = csv.DictWriter(output, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
        text = output.getvalue()
        if has_bom:
            text = "\ufeff" + text
        csv_path.write_text(text, encoding="utf-8")
        stats["changed_files"] += 1
        stats["rows_changed"] += int(item["rows_changed"])
        stats["replacements"] += int(item["replacements"])
        stats["paths"].append(str(csv_path))
    return stats


def _apply_migration(repo_root: Path, plan: dict[str, Any], status: str) -> dict[str, Any]:
    source_path = _assert_safe_path(repo_root, Path(plan["source_path"]))
    target_path = _assert_safe_path(repo_root, Path(plan["target_path"]), allow_missing=True)
    history_root = _assert_safe_path(repo_root, Path(plan["history_root"]), allow_missing=True)

    task_file = _update_task_status_markers(source_path, status, plan["plan_version"])

    if target_path.exists():
        _safe_rmtree(target_path, repo_root)

    _safe_move(source_path, target_path, repo_root)
    csv_stats = _rewrite_csv_files(repo_root, plan)
    _update_history_index(history_root, plan["package_name"], status, plan["target_rel"], plan["plan_version"])
    return {
        "task_file": str(task_file) if task_file else "",
        "target_path": str(target_path),
        "csv_stats": csv_stats,
    }


def _restore_from_backup(repo_root: Path, journal: dict[str, Any]) -> dict[str, Any]:
    plan = journal["plan"]
    backup = journal.get("backup") or {}

    source_path = _assert_safe_path(repo_root, Path(plan["source_path"]), allow_missing=True)
    target_path = _assert_safe_path(repo_root, Path(plan["target_path"]), allow_missing=True)
    source_snapshot = _assert_safe_path(repo_root, Path(backup["source_snapshot"]), allow_missing=False)
    target_before_raw = backup.get("target_before") or ""
    target_before = _assert_safe_path(repo_root, Path(target_before_raw), allow_missing=False) if target_before_raw else None

    if source_path.exists():
        _safe_rmtree(source_path, repo_root)
    shutil.copytree(source_snapshot, source_path, dirs_exist_ok=True)

    if target_before is not None:
        if target_path.exists():
            _safe_rmtree(target_path, repo_root)
        shutil.copytree(target_before, target_path, dirs_exist_ok=True)
    else:
        if target_path.exists():
            _safe_rmtree(target_path, repo_root)

    restored_files: list[str] = []
    for dst in backup.get("issues_files", []):
        backup_csv = _assert_safe_path(repo_root, Path(dst), allow_missing=False)
        rel_parts = backup_csv.parts
        indices = [i for i, name in enumerate(rel_parts) if name == "issues"]
        if not indices:
            continue
        idx = indices[-1]
        rel = Path(*rel_parts[idx:])
        original = _assert_safe_path(repo_root, repo_root / rel, allow_missing=True)
        _copy_file(backup_csv, original)
        restored_files.append(str(original))

    return {"source_path": str(source_path), "target_path": str(target_path), "restored_issues": restored_files}


def _resolve_journal_for_package(repo_root: Path, package_name: str, plan_version: str) -> Path:
    jdir = _journal_dir(repo_root)
    if plan_version in {"v1", "v2"}:
        path = _journal_file(repo_root, plan_version, package_name)
        if not path.exists():
            raise FileNotFoundError(f"未找到事务日志: {path}")
        return path
    cands = sorted(jdir.glob(f"*_{package_name}.json"))
    if len(cands) == 1:
        return _assert_safe_path(repo_root, cands[0], allow_missing=False)
    if not cands:
        raise FileNotFoundError(f"未找到事务日志（package={package_name}）")
    raise RuntimeError(f"找到多个事务日志，请显式指定 --plan-version: {[p.name for p in cands]}")


def _build_dry_run_preview(plan: dict[str, Any], backup_enabled: bool, yes: bool) -> dict[str, Any]:
    return {
        "package_name": plan["package_name"],
        "plan_version": plan["plan_version"],
        "source_path": plan["source_path"],
        "target_path": plan["target_path"],
        "target_rel": plan["target_rel"],
        "source_prefix": plan["source_prefix"],
        "target_prefix": plan["target_prefix"],
        "backup_enabled": backup_enabled,
        "yes": yes,
        "issues_rewrite": {
            "changed_files": plan["csv_changes"]["changed_files"],
            "rows_changed": plan["csv_changes"]["rows_changed"],
            "replacements": plan["csv_changes"]["replacements"],
            "paths": [x["path"] for x in plan["csv_changes"]["files"]],
        },
    }


def migrate_one(
    *,
    repo_root: Path,
    package: str,
    status: str,
    plan_version: str,
    dry_run: bool,
    backup: bool,
    yes: bool,
    resume: bool,
    rollback: bool,
) -> ExecutionReport:
    report = ExecutionReport("migrate_package")
    report.set_context(
        package=package,
        status=status,
        plan_version=plan_version,
        dry_run=dry_run,
        backup=backup,
        yes=yes,
        resume=resume,
        rollback=rollback,
    )

    if status not in ALLOWED_STATUS:
        report.mark_failed("校验参数", ["status"], f"非法 status: {status}")
        return report

    try:
        if rollback:
            journal_path = _resolve_journal_for_package(repo_root, package, plan_version)
            journal = _load_journal(journal_path)
            token = str(journal.get("fencing_token") or uuid.uuid4())
            lock_path = _acquire_lock(repo_root, token)
            try:
                restored = _restore_from_backup(repo_root, journal)
                journal["phase"] = "rolled_back"
                journal["rolled_back_at"] = datetime.now().isoformat(timespec="seconds")
                journal["rollback_result"] = restored
                _save_journal(journal_path, journal)
            finally:
                _release_lock(lock_path)
            report.mark_completed("rollback", str(journal_path), "检查 source/target/issues 已恢复")
            report.set_context(rollback_result=restored, journal=str(journal_path))
            report.mark_success("rollback 完成")
            return report

        if resume:
            if dry_run:
                report.mark_failed("参数门禁", ["resume"], "--resume 不支持 --dry-run")
                return report
            if not yes:
                report.mark_failed("写操作门禁", ["resume"], "未携带 --yes，禁止写操作")
                return report
            if not backup:
                report.mark_failed("备份门禁", ["resume"], "resume 必须开启 --backup")
                return report

            journal_path = _resolve_journal_for_package(repo_root, package, plan_version)
            journal = _load_journal(journal_path)
            token = str(journal.get("fencing_token") or uuid.uuid4())
            lock_path = _acquire_lock(repo_root, token)
            try:
                phase = journal.get("phase", "unknown")
                plan = journal.get("plan") or {}
                if phase == "completed":
                    report.mark_completed("resume", str(journal_path), "事务已完成，无需重复执行")
                    report.set_context(journal=str(journal_path), phase=phase)
                    report.mark_success("resume 完成（无操作）")
                    return report
                if phase not in {"prepared", "init"}:
                    report.mark_failed("resume", ["检查 journal phase"], f"不支持的 phase: {phase}")
                    return report

                if phase == "init":
                    backup_root = _assert_safe_path(repo_root, Path(journal["backup_root"]), allow_missing=True)
                    backup_info = _backup_prepare(repo_root, plan, backup_root)
                    journal["backup"] = backup_info
                    journal["phase"] = "prepared"
                    journal["prepared_at"] = datetime.now().isoformat(timespec="seconds")
                    _save_journal(journal_path, journal)

                apply_result = _apply_migration(repo_root, plan, journal.get("status", status))
                journal["phase"] = "completed"
                journal["applied_at"] = datetime.now().isoformat(timespec="seconds")
                journal["apply_result"] = apply_result
                _save_journal(journal_path, journal)
            finally:
                _release_lock(lock_path)
            report.mark_completed("resume", str(journal_path), "检查迁移完成并更新 journal")
            report.set_context(journal=str(journal_path))
            report.mark_success("resume 完成")
            return report

        plan = _build_plan(repo_root, package, plan_version)
        report.mark_completed("解析迁移计划", plan["target_path"], "检查 source/target/refs 改写计划已生成")
        preview = _build_dry_run_preview(plan, backup, yes)
        report.set_context(preview=preview, plan=plan)

        if dry_run:
            report.mark_success("dry-run 完成（未写入）")
            return report

        if not yes:
            report.mark_failed("写操作门禁", ["追加 --yes"], "未携带 --yes，禁止写操作")
            return report

        if not backup:
            report.mark_failed("备份门禁", ["开启 --backup"], "migrate 默认要求开启备份，禁止在无备份下写入")
            return report

        git_gate = _enforce_git_gate(repo_root)
        report.set_context(git_gate=git_gate)
        report.mark_completed("git 门禁校验", git_gate.get("message", ""), "检查工作区干净且存在 HEAD")

        token = str(uuid.uuid4())
        lock_path = _acquire_lock(repo_root, token)
        backup_root = _assert_safe_path(
            repo_root,
            get_workspace_path(str(repo_root)) / BACKUP_DIR / f"{plan['plan_version']}_{plan['package_name']}_{datetime.now().strftime('%Y%m%d%H%M%S')}",
            allow_missing=True,
        )
        journal_path = _journal_file(repo_root, plan["plan_version"], plan["package_name"])

        try:
            if journal_path.exists():
                old = _load_journal(journal_path)
                if old.get("phase") not in {"completed", "rolled_back"}:
                    raise RuntimeError(
                        f"检测到未完成事务日志: {journal_path}（phase={old.get('phase')}），请先 --resume 或 --rollback"
                    )

            journal = {
                "version": 1,
                "fencing_token": token,
                "created_at": datetime.now().isoformat(timespec="seconds"),
                "phase": "init",
                "status": status,
                "plan": plan,
                "backup_root": str(backup_root),
            }
            _save_journal(journal_path, journal)

            backup_info = _backup_prepare(repo_root, plan, backup_root)
            journal["backup"] = backup_info
            journal["phase"] = "prepared"
            journal["prepared_at"] = datetime.now().isoformat(timespec="seconds")
            _save_journal(journal_path, journal)
            report.mark_completed("prepare 阶段", str(backup_root), "检查 backup 已落盘且可恢复")

            apply_result = _apply_migration(repo_root, plan, status)
            journal["phase"] = "completed"
            journal["applied_at"] = datetime.now().isoformat(timespec="seconds")
            journal["apply_result"] = apply_result
            _save_journal(journal_path, journal)
            report.mark_completed("apply 阶段", apply_result["target_path"], "检查 source 已迁移到 history")

            report.set_context(journal=str(journal_path), backup_root=str(backup_root), apply_result=apply_result)
            report.mark_success(str(plan["target_path"]))
            return report
        finally:
            _release_lock(lock_path)

    except Exception as exc:
        report.mark_failed(
            "执行 migrate",
            ["检查 dry-run 输出", "必要时执行 --resume 或 --rollback", "修复后重试"],
            str(exc),
        )
        return report


def _collect_all_packages(repo_root: Path, plan_version: str) -> list[tuple[str, str]]:
    targets: list[tuple[str, str]] = []
    if plan_version in {"auto", "v1"}:
        v1_root = _assert_safe_path(repo_root, get_plan_path(str(repo_root)), allow_missing=True)
        if v1_root.exists():
            for entry in sorted(v1_root.iterdir()):
                if entry.is_dir() and not entry.name.startswith("."):
                    targets.append((entry.name, "v1"))
    if plan_version in {"auto", "v2"}:
        v2_root = _assert_safe_path(repo_root, get_workspace_path(str(repo_root)) / "plan_v2", allow_missing=True)
        if v2_root.exists():
            for entry in sorted(v2_root.iterdir()):
                if entry.is_dir() and not entry.name.startswith("."):
                    targets.append((entry.name, "v2"))
    return targets


@script_error_handler
def main() -> None:
    setup_encoding()
    parser = argparse.ArgumentParser(description="迁移 HelloAgents_v8 方案包（带安全门禁）")
    parser.add_argument("package", nargs="?", help="方案包名称或目录路径")
    parser.add_argument("--path", default=None, help="项目根目录 (默认: 当前目录)")
    parser.add_argument("--status", choices=sorted(ALLOWED_STATUS), default="completed", help="迁移状态")
    parser.add_argument("--plan-version", choices=["auto", "v1", "v2"], default="auto", help="方案包版本过滤")
    parser.add_argument("--all", action="store_true", help="批量迁移所有方案包")
    parser.add_argument("--dry-run", action="store_true", help="仅预览，不写入")
    parser.add_argument("--backup", dest="backup", action="store_true", default=True, help="开启迁移前备份（默认开启）")
    parser.add_argument("--no-backup", dest="backup", action="store_false", help="关闭备份（不推荐）")
    parser.add_argument("--yes", action="store_true", help="确认执行写操作（未带则禁止写）")
    parser.add_argument("--resume", action="store_true", help="从未完成 journal 继续执行")
    parser.add_argument("--rollback", action="store_true", help="按 journal 回滚到迁移前状态")
    args = parser.parse_args()

    root = validate_base_path(args.path)
    repo_root = _assert_safe_path(root, root)

    if args.resume and args.rollback:
        report = ExecutionReport("migrate_package")
        report.mark_failed("参数校验", ["--resume 或 --rollback 二选一"], "不能同时指定 --resume 和 --rollback")
        report.print_report()
        raise SystemExit(1)

    if args.all and (args.resume or args.rollback):
        report = ExecutionReport("migrate_package")
        report.mark_failed("参数校验", ["去掉 --all 或去掉 --resume/--rollback"], "批量模式不支持 resume/rollback")
        report.print_report()
        raise SystemExit(1)

    if args.all:
        packages = _collect_all_packages(repo_root, args.plan_version)
        summary = ExecutionReport("migrate_package")
        summary.set_context(mode="all", total=len(packages), dry_run=args.dry_run, yes=args.yes, backup=args.backup)
        if not packages:
            summary.mark_success("无可迁移方案包")
            summary.print_report()
            raise SystemExit(0)

        failed = []
        for package_name, pkg_version in packages:
            r = migrate_one(
                repo_root=repo_root,
                package=package_name,
                status=args.status,
                plan_version=pkg_version,
                dry_run=args.dry_run,
                backup=args.backup,
                yes=args.yes,
                resume=False,
                rollback=False,
            )
            if r.success:
                summary.mark_completed(f"迁移 {package_name}", r.context.get("plan", {}).get("target_path", ""), "检查执行成功")
            else:
                failed.append({"package": package_name, "error": r.error_message, "failed_at": r.failed_at})

        if failed:
            summary.set_context(failed=failed)
            summary.mark_failed("批量迁移", [x["package"] for x in failed], f"{len(failed)} 个包失败")
            summary.print_report()
            raise SystemExit(1)

        summary.mark_success(f"批量迁移完成（{len(packages)} 个）")
        summary.print_report()
        raise SystemExit(0)

    if not args.package:
        parser.print_help()
        raise SystemExit(1)

    report = migrate_one(
        repo_root=repo_root,
        package=args.package,
        status=args.status,
        plan_version=args.plan_version,
        dry_run=args.dry_run,
        backup=args.backup,
        yes=args.yes,
        resume=args.resume,
        rollback=args.rollback,
    )
    report.print_report()
    raise SystemExit(0 if report.success else 1)


if __name__ == "__main__":
    main()
