#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Iterable, Tuple

from utils import configure_utf8_io

sys.dont_write_bytecode = True
configure_utf8_io()


def _detect_git_root(cwd: Path) -> Path | None:
    proc = subprocess.run(
        ["git", "rev-parse", "--show-toplevel"],
        cwd=str(cwd),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if proc.returncode != 0:
        return None
    git_root = (proc.stdout or "").strip()
    if not git_root:
        return None
    return Path(git_root).resolve()


def _iter_tracked_bytecode_paths(*, skill_root: Path, git_root: Path) -> list[str]:
    try:
        rel = skill_root.resolve().relative_to(git_root.resolve())
    except ValueError:
        return []

    prefix = rel.as_posix()
    proc = subprocess.run(
        [
            "git",
            "ls-files",
            "-z",
            "--",
            f":(glob){prefix}/**/__pycache__/**",
            f":(glob){prefix}/**/*.pyc",
            f":(glob){prefix}/**/*.pyo",
        ],
        cwd=str(git_root),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if proc.returncode != 0:
        return []

    return [item for item in (proc.stdout or "").split("\0") if item.strip()]


def _check_no_tracked_bytecode(*, scripts_dir: Path) -> None:
    git_root = _detect_git_root(scripts_dir)
    if not git_root:
        return

    tracked = _iter_tracked_bytecode_paths(skill_root=scripts_dir.parent, git_root=git_root)
    if not tracked:
        return

    preview_limit = 20
    preview = tracked[:preview_limit]
    remainder = len(tracked) - len(preview)
    suffix = "" if remainder <= 0 else f"\n  ...(另有 {remainder} 条)"
    detail = "\n".join([*(f"  - {item}" for item in preview)]) + suffix
    raise SystemExit(
        "\n".join(
            [
                "检测到被 Git 跟踪的 Python 运行产物（应从仓库移除，并保持由 .gitignore 忽略）：",
                detail.strip(),
            ]
        ).strip()
    )


def _run(cmd: list[str], *, cwd: Path) -> str:
    proc = subprocess.run(
        cmd,
        cwd=str(cwd),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if proc.returncode != 0:
        stdout = (proc.stdout or "").strip()
        stderr = (proc.stderr or "").strip()
        cwd_posix = str(cwd).replace("\\", "/")
        detail = "\n".join(
            [
                "命令执行失败：",
                f"  cmd: {' '.join(cmd)}",
                f"  cwd: {cwd_posix}",
                "---- stdout ----",
                stdout,
                "---- stderr ----",
                stderr,
            ]
        ).strip()
        raise SystemExit(detail)
    return (proc.stdout or "").strip()


def _script_paths(scripts_dir: Path) -> Tuple[Path, Path, Path]:
    create_script = scripts_dir / "create_package.py"
    validate_script = scripts_dir / "validate_package.py"
    harden_script = scripts_dir / "harden_package.py"
    missing = [p.name for p in (create_script, validate_script, harden_script) if not p.exists()]
    if missing:
        raise SystemExit(f"缺少脚本：{', '.join(missing)}")
    return create_script, validate_script, harden_script


def _check_one(
    *,
    scripts_dir: Path,
    project_root: Path,
    delivery_intent: str,
    prototype_mode: str,
) -> None:
    create_script, validate_script, harden_script = _script_paths(scripts_dir)
    feature = f"binding-check-{delivery_intent.lower()}-{prototype_mode.lower()}"

    pkg_text = _run(
        [
            sys.executable,
            str(create_script),
            feature,
            "--path",
            str(project_root),
            "--delivery-intent",
            delivery_intent,
            "--prototype-mode",
            prototype_mode,
        ],
        cwd=scripts_dir,
    )
    pkg_path = Path(pkg_text.splitlines()[-1].strip())

    _run([sys.executable, str(validate_script), str(pkg_path), "--path", str(project_root)], cwd=scripts_dir)
    _run([sys.executable, str(harden_script), str(pkg_path), "--path", str(project_root)], cwd=scripts_dir)
    _run([sys.executable, str(validate_script), str(pkg_path), "--path", str(project_root)], cwd=scripts_dir)


def _iter_modes(all_modes: bool) -> Iterable[Tuple[str, str]]:
    if not all_modes:
        return [("FULLSTACK", "FRONTEND_AS_PROTOTYPE")]
    delivery_intents = ["FULLSTACK", "FRONTEND_ONLY", "BACKEND_ONLY"]
    prototype_modes = ["SEPARATE", "FRONTEND_AS_PROTOTYPE", "SKIP"]
    return [(d, p) for d in delivery_intents for p in prototype_modes]


def main() -> int:
    parser = argparse.ArgumentParser(
        description="HelloAgents v9 绑定一致性检查：create -> validate -> harden -> validate（在临时目录执行）"
    )
    parser.add_argument("--all-modes", action="store_true", help="覆盖所有 delivery_intent × prototype_mode 组合")
    parser.add_argument("--keep-temp", action="store_true", help="保留临时目录，便于人工查看输出")
    args = parser.parse_args()

    scripts_dir = Path(__file__).resolve().parent
    _check_no_tracked_bytecode(scripts_dir=scripts_dir)
    temp_root = Path(tempfile.mkdtemp(prefix="helloagents-v9-bindings-")).resolve()
    try:
        for delivery_intent, prototype_mode in _iter_modes(args.all_modes):
            _check_one(
                scripts_dir=scripts_dir,
                project_root=temp_root,
                delivery_intent=delivery_intent,
                prototype_mode=prototype_mode,
            )
    finally:
        if args.keep_temp:
            print(str(temp_root).replace("\\", "/"))
        else:
            shutil.rmtree(temp_root, ignore_errors=True)

    print("[OK] bindings ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
