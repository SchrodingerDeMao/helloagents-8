#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from __future__ import annotations

import argparse
import csv
import hashlib
import re
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Sequence

sys.dont_write_bytecode = True

from utils import (  # noqa: E402
    configure_utf8_io,
    load_template,
    parse_manifest_meta,
    read_text,
    render_template,
    resolve_package_path,
    slugify_feature,
    utc_now_iso,
)

SSOT_REL_PATHS: Sequence[str] = (
    "tracks/product/requirement-source.md",
    "tracks/product/prd.md",
    "tracks/data/schema-baseline.md",
    "tracks/data/interaction-model.md",
)

META_LINE_RE = re.compile(r"^(>\s*\*\*@(?P<key>[a-zA-Z0-9_]+):\*\*\s*)(?P<value>.*)$")
PARENT_REF_BEGIN = "<!-- HA_PARENT_REF:BEGIN v1 -->"
PARENT_REF_END = "<!-- HA_PARENT_REF:END v1 -->"
CHILD_REF_PREFIX = "ha_child_package:v1="


def _to_rel_posix(path: Path, *, base: Path) -> str:
    return str(path.resolve().relative_to(base.resolve())).replace("\\", "/")


def _to_posix(path: Path) -> str:
    return str(path).replace("\\", "/")


def _confirm_apply(*, yes: bool, prompt: str) -> None:
    if yes:
        return
    if not sys.stdin.isatty():
        raise SystemExit("非交互环境下必须提供 `--yes` 才能执行写入（避免脚本卡死）。")
    answer = input(prompt).strip().lower()
    if answer not in {"y", "yes"}:
        raise SystemExit("已取消写入。")


def _update_manifest_meta(manifest_path: Path, updates: Dict[str, str]) -> None:
    lines = read_text(manifest_path).splitlines()
    out: List[str] = []
    seen: set[str] = set()
    for line in lines:
        m = META_LINE_RE.match(line)
        if not m:
            out.append(line)
            continue
        key = m.group("key")
        prefix = m.group(1)
        if key in updates:
            out.append(f"{prefix}{updates[key]}")
            seen.add(key)
        else:
            out.append(line)

    insert_at = 0
    for i, line in enumerate(out):
        if line.startswith("> **@phase:**"):
            insert_at = i
            break
    for key, value in updates.items():
        if key in seen:
            continue
        out.insert(insert_at, f"> **@{key}:** {value}")
        insert_at += 1

    manifest_path.write_text("\n".join(out).rstrip() + "\n", encoding="utf-8")


def _compute_parent_ssot_hash(parent_package_root: Path) -> str:
    parts: List[str] = []
    for rel in SSOT_REL_PATHS:
        path = parent_package_root / rel
        if not path.exists():
            raise SystemExit(f"父包缺少 SSOT 文件：{_to_posix(path)}")
        parts.append(read_text(path))
    bundle = "\n\n".join(parts).encode("utf-8")
    return hashlib.sha256(bundle).hexdigest()


def _upsert_parent_ref_block(
    requirement_source_path: Path,
    *,
    parent_package_rel: str,
    parent_task_node_id: str,
    parent_ledger_id: str,
) -> None:
    text = read_text(requirement_source_path)
    template_dir = Path(__file__).resolve().parent.parent / "helloagents-templates"
    template_name = "tracks-product-parent-ref-block-template.md"
    block = render_template(
        load_template(template_dir, template_name),
        {
            "PARENT_PACKAGE": parent_package_rel,
            "PARENT_TASK_NODE_ID": parent_task_node_id,
            "PARENT_LEDGER_ID": parent_ledger_id,
        },
    ).strip()
    block_lines = block.splitlines()
    if not block_lines:
        raise SystemExit(f"父引用模板为空：{template_name}")
    if block_lines[0].strip() != PARENT_REF_BEGIN or block_lines[-1].strip() != PARENT_REF_END:
        raise SystemExit(f"父引用模板锚点缺失：{template_name}")

    lines = text.splitlines()
    if PARENT_REF_BEGIN in lines and PARENT_REF_END in lines:
        begin = lines.index(PARENT_REF_BEGIN)
        end = lines.index(PARENT_REF_END, begin + 1)
        new_lines = lines[:begin] + block_lines + lines[end + 1 :]
    else:
        insert_at = 1 if lines and lines[0].startswith("#") else 0
        new_lines = lines[:insert_at] + [""] + block_lines + [""] + lines[insert_at:]

    requirement_source_path.write_text("\n".join(new_lines).rstrip() + "\n", encoding="utf-8")


def _append_child_ref_to_parent_ledger(
    *,
    parent_ledger_path: Path,
    parent_task_node_id: str,
    child_package_rel: str,
) -> None:
    token = f"{CHILD_REF_PREFIX}{child_package_rel}"
    with parent_ledger_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        header = list(reader.fieldnames or [])
        rows = [dict(r) for r in reader]

    if "deliverable_refs" not in header:
        raise SystemExit(f"父台账缺少列 deliverable_refs：{_to_posix(parent_ledger_path)}")

    matched = False
    for row in rows:
        if (row.get("task_node_id") or "").strip() != parent_task_node_id:
            continue
        matched = True
        values = [v.strip() for v in (row.get("deliverable_refs") or "").split("|") if v.strip()]
        if token not in values:
            values.append(token)
            row["deliverable_refs"] = "|".join(values)
        break

    if not matched:
        raise SystemExit(
            f"父台账中未找到父节点 task_node_id：{parent_task_node_id}（{_to_posix(parent_ledger_path)}）"
        )

    with parent_ledger_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=header, extrasaction="ignore", lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def _run_create_package(*, scripts_dir: Path, cmd: List[str]) -> Path:
    proc = subprocess.run(cmd, cwd=str(scripts_dir), capture_output=True, text=True, encoding="utf-8")
    if proc.returncode != 0:
        raise SystemExit(
            "\n".join(
                [
                    "create_package 执行失败：",
                    f"cmd: {' '.join(cmd)}",
                    "---- stdout ----",
                    (proc.stdout or "").strip(),
                    "---- stderr ----",
                    (proc.stderr or "").strip(),
                ]
            ).strip()
        )

    out_lines = [ln.strip() for ln in (proc.stdout or "").splitlines() if ln.strip()]
    if not out_lines:
        raise SystemExit("create_package 未返回方案包路径。")
    return Path(out_lines[-1]).resolve()


def main() -> int:
    configure_utf8_io()
    parser = argparse.ArgumentParser(description="创建 HelloAgents v9 子方案包（可多级）：dry-run 默认，--apply 才写入")
    parser.add_argument("child_feature", help="子方案包 feature 名")
    parser.add_argument("--path", default=".", help="项目根目录（默认当前目录）")
    parser.add_argument("--parent-package", required=True, help="父包路径或包名")
    parser.add_argument("--parent-task-node-id", required=True, help="父包内要外提的父节点 task_node_id")
    parser.add_argument("--parent-ledger-id", required=True, help="父节点所在 ledger_id（如 integration/fe-be）")
    parser.add_argument("--child-plan-topology", default="FLAT", choices=["FLAT", "TREE"], help="子包拓扑（默认 FLAT）")
    parser.add_argument("--inherit-meta", dest="inherit_meta", action="store_true", default=True, help="继承父包 meta（默认开启）")
    parser.add_argument("--no-inherit-meta", dest="inherit_meta", action="store_false", help="不继承父包 meta，使用 create_package 默认值")
    parser.add_argument("--no-update-parent-ledger", action="store_true", help="只创建子包，不回写父包 ledger")
    parser.add_argument("--apply", action="store_true", help="执行写入（默认 dry-run）")
    parser.add_argument("--yes", action="store_true", help="配合 --apply 跳过交互确认")
    args = parser.parse_args()

    project_root = Path(args.path).resolve()
    scripts_dir = Path(__file__).resolve().parent

    parent_package_root = resolve_package_path(project_root, args.parent_package)
    parent_manifest_path = parent_package_root / "manifest.md"
    if not parent_manifest_path.exists():
        raise SystemExit(f"缺少父包 manifest：{_to_posix(parent_manifest_path)}")

    parent_ledger_rel = f"ledgers/{args.parent_ledger_id.strip()}/ledger.csv"
    parent_ledger_path = parent_package_root / parent_ledger_rel
    if not parent_ledger_path.exists():
        raise SystemExit(f"父台账不存在：{_to_posix(parent_ledger_path)}")

    parent_meta = parse_manifest_meta(read_text(parent_manifest_path))
    parent_package_rel = _to_rel_posix(parent_package_root, base=project_root)
    parent_task_node_id = args.parent_task_node_id.strip()
    parent_ledger_id = args.parent_ledger_id.strip()

    feature_slug = slugify_feature(args.child_feature)
    parent_slug = re.sub(r"[^a-zA-Z0-9._-]+", "-", parent_task_node_id).replace(".", "-").strip("-") or "node"
    child_feature = f"{feature_slug}__child__{parent_slug}"

    create_cmd: List[str] = [
        sys.executable,
        str(scripts_dir / "create_package.py"),
        child_feature,
        "--path",
        str(project_root),
        "--phase",
        "A",
        "--requirement-score",
        "0",
        "--plan-topology",
        args.child_plan_topology,
    ]

    if args.inherit_meta:
        mappings = {
            "delivery_intent": "--delivery-intent",
            "prototype_mode": "--prototype-mode",
            "integration_profile": "--integration-profile",
            "package_size_mode": "--package-size-mode",
            "frontend_stack": "--frontend-stack",
            "backend_stack": "--backend-stack",
            "schema_truth_source": "--schema-truth-source",
            "kb_sync_mode": "--kb-sync-mode",
            "kb_sync_backend_paths": "--kb-sync-backend-paths",
            "kb_sync_frontend_paths": "--kb-sync-frontend-paths",
            "kb_sync_integration_paths": "--kb-sync-integration-paths",
            "kb_sync_test_paths": "--kb-sync-test-paths",
            "kb_sync_data_paths": "--kb-sync-data-paths",
        }
        for key, flag in mappings.items():
            value = (parent_meta.get(key) or "").strip()
            if value:
                create_cmd.extend([flag, value])

    print(f"父包：{_to_posix(parent_package_root)}")
    print(f"- parent_task_node_id: {parent_task_node_id}")
    print(f"- parent_ledger_id: {parent_ledger_id}")
    print(f"- child_feature: {child_feature}")
    print(f"- mode: {'apply' if args.apply else 'dry-run'}")
    print(f"- create command: {' '.join(create_cmd)}")

    if not args.apply:
        print("dry-run 结束：追加 --apply --yes 后执行创建与回链写入。")
        return 0

    _confirm_apply(yes=bool(args.yes), prompt="确认创建子包并按配置回写父包？输入 yes 继续：")

    child_package_root = _run_create_package(scripts_dir=scripts_dir, cmd=create_cmd)
    child_package_rel = _to_rel_posix(child_package_root, base=project_root)
    freeze_at = utc_now_iso()
    freeze_sha256 = _compute_parent_ssot_hash(parent_package_root)

    child_manifest_path = child_package_root / "manifest.md"
    _update_manifest_meta(
        child_manifest_path,
        {
            "package_kind": "CHILD",
            "parent_package": parent_package_rel,
            "parent_task_node_id": parent_task_node_id,
            "parent_ledger_id": parent_ledger_id,
            "parent_freeze_at": freeze_at,
            "parent_freeze_sha256": freeze_sha256,
        },
    )

    child_req_path = child_package_root / "tracks" / "product" / "requirement-source.md"
    if not child_req_path.exists():
        raise SystemExit(f"子包缺少 requirement-source：{_to_posix(child_req_path)}")
    _upsert_parent_ref_block(
        child_req_path,
        parent_package_rel=parent_package_rel,
        parent_task_node_id=parent_task_node_id,
        parent_ledger_id=parent_ledger_id,
    )

    if not args.no_update_parent_ledger:
        _append_child_ref_to_parent_ledger(
            parent_ledger_path=parent_ledger_path,
            parent_task_node_id=parent_task_node_id,
            child_package_rel=child_package_rel,
        )

    print(f"[+] created child package: {child_package_rel}")
    print(f"[~] updated child manifest: {_to_rel_posix(child_manifest_path, base=project_root)}")
    print(f"[~] updated child requirement-source: {_to_rel_posix(child_req_path, base=project_root)}")
    if args.no_update_parent_ledger:
        print("[~] skipped parent ledger update (--no-update-parent-ledger)")
    else:
        print(f"[~] updated parent ledger: {_to_rel_posix(parent_ledger_path, base=project_root)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
