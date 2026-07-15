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

from utils import (
    META_LINE_RE,
    PHASE_ORDER,
    configure_utf8_io,
    effective_integration_profile,
    effective_package_size_mode,
    effective_plan_topology,
    enabled_modules_from_manifest_meta,
    normalize_phase,
    parse_manifest_meta,
    parse_requirement_score,
    phase_gte,
    read_text,
    resolve_package_path,
    write_text,
)


MODULE_ORDER: Tuple[str, ...] = (
    "data/schema-baseline",
    "data/interaction-model",
    "ui/prototype",
    "ui/frontend-prototype",
    "integration/contract-freeze",
    "frontend/static",
    "backend/implementation",
    "integration/fe-be",
    "test/frontend-acceptance",
    "test/backend-acceptance",
    "test/integration-acceptance",
    "meta/final-review",
)


def _sort_modules(modules: Set[str]) -> List[str]:
    present = [m for m in MODULE_ORDER if m in modules]
    extra = sorted([m for m in modules if m not in MODULE_ORDER])
    return present + extra


def _parse_modules_csv(raw: str | None) -> Set[str]:
    return {m.strip() for m in (raw or "").split(",") if m.strip()}


def _ensure_ssot_ready(package_root: Path) -> None:
    prd = read_text(package_root / "tracks/product/prd.md")
    schema = read_text(package_root / "tracks/data/schema-baseline.md")
    model = read_text(package_root / "tracks/data/interaction-model.md")

    if "tracks/product/requirement-source.md" not in prd:
        raise SystemExit("SSOT 门禁未通过：`tracks/product/prd.md` 必须引用 `tracks/product/requirement-source.md`")
    if "tracks/product/requirement-source.md" not in schema or "tracks/product/prd.md" not in schema:
        raise SystemExit("SSOT 门禁未通过：`tracks/data/schema-baseline.md` 必须引用 requirement-source + prd")
    if "tracks/product/requirement-source.md" not in model or "tracks/data/schema-baseline.md" not in model:
        raise SystemExit("SSOT 门禁未通过：`tracks/data/interaction-model.md` 必须引用 requirement-source + schema-baseline")


def _ledger_complete(ledger_path: Path) -> bool:
    if not ledger_path.exists():
        return False
    with ledger_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        rows = list(reader)
    if not rows:
        return False
    for row in rows:
        state = (row.get("state") or "").strip()
        if state not in {"DONE", "SKIPPED"}:
            return False
    return True


def _require_ledger_complete(package_root: Path, module: str) -> None:
    ledger_path = package_root / "ledgers" / module / "ledger.csv"
    if not _ledger_complete(ledger_path):
        raise SystemExit(f"阶段门禁未通过：需要先完成 `{module}` 台账：`{ledger_path.as_posix()}`")


def _upsert_manifest_meta(manifest_text: str, updates: Dict[str, str]) -> str:
    lines = (manifest_text or "").splitlines()
    replaced: Set[str] = set()
    out: List[str] = []

    for line in lines:
        m = META_LINE_RE.match(line.strip())
        if m and m.group("key") in updates:
            key = m.group("key")
            out.append(f"> **@{key}:** {updates[key]}")
            replaced.add(key)
        else:
            out.append(line)

    missing = [k for k in updates.keys() if k not in replaced]
    if not missing:
        return "\n".join(out).rstrip() + "\n"

    insert_at = 0
    for i, line in enumerate(out):
        if line.startswith("#"):
            insert_at = i + 1
            break

    while insert_at < len(out) and out[insert_at].strip() == "":
        insert_at += 1
    while insert_at < len(out) and out[insert_at].lstrip().startswith("> **@"):
        insert_at += 1

    missing_lines = [f"> **@{k}:** {updates[k]}" for k in missing]
    out = out[:insert_at] + missing_lines + out[insert_at:]
    return "\n".join(out).rstrip() + "\n"


def _current_enabled_modules(meta: Dict[str, str]) -> Set[str]:
    raw = (meta.get("enabled_task_modules") or "auto").strip()
    if raw != "auto":
        return _parse_modules_csv(raw)
    return set(enabled_modules_from_manifest_meta(meta))


def _expected_test_module(delivery_intent: str) -> str:
    if delivery_intent == "FRONTEND_ONLY":
        return "test/frontend-acceptance"
    if delivery_intent == "BACKEND_ONLY":
        return "test/backend-acceptance"
    return "test/integration-acceptance"


def _format_score(score: float) -> str:
    if score.is_integer():
        return str(int(score))
    return str(score).rstrip("0").rstrip(".")


def _apply_phase_gates(
    *,
    package_root: Path,
    delivery_intent: str,
    target_phase: str,
    requirement_score: float | None,
    modules: Set[str],
) -> Set[str]:
    if phase_gte(target_phase, "E"):
        _ensure_ssot_ready(package_root)
        if requirement_score is None or requirement_score < 9:
            score_display = "[?]" if requirement_score is None else _format_score(requirement_score)
            raise SystemExit(f"阶段门禁未通过：进入阶段 E+ 需要 @requirement_score>=9，当前={score_display}")

    meta_modules = {m for m in modules if m.startswith("meta/")}
    if meta_modules and target_phase != "H":
        raise SystemExit(f"阶段 {target_phase} 不允许启用 meta 模块：{', '.join(sorted(meta_modules))}")

    if target_phase in {"A", "B", "C", "D"}:
        forbidden = {m for m in modules if not m.startswith("data/")}
        if forbidden:
            raise SystemExit(f"阶段 {target_phase} 不允许启用模块：{', '.join(sorted(forbidden))}")

    if target_phase == "E":
        forbidden = {
            m
            for m in modules
            if (m.startswith("integration/") and m != "integration/contract-freeze") or m.startswith("test/")
        }
        if forbidden:
            raise SystemExit(f"阶段 E 不允许启用对接/测试模块：{', '.join(sorted(forbidden))}")

    if target_phase == "F":
        early_tests = {"test/frontend-acceptance", "test/backend-acceptance"}
        forbidden = {
            m
            for m in modules
            if (m.startswith("integration/") and m != "integration/contract-freeze")
            or (m.startswith("test/") and m not in early_tests)
        }
        if forbidden:
            raise SystemExit(f"阶段 F 不允许启用对接/测试模块：{', '.join(sorted(forbidden))}")

    if target_phase == "G":
        early_tests = {"test/frontend-acceptance", "test/backend-acceptance"}
        forbidden = {m for m in modules if m.startswith("test/") and m not in early_tests}
        if forbidden:
            raise SystemExit(f"阶段 G 不允许启用测试模块：{', '.join(sorted(forbidden))}")
        if delivery_intent == "FULLSTACK":
            if not {"frontend/static", "backend/implementation"}.issubset(modules):
                raise SystemExit("阶段 G 需要同时启用 `frontend/static` 与 `backend/implementation`")
            _require_ledger_complete(package_root, "frontend/static")
            _require_ledger_complete(package_root, "backend/implementation")
            modules.add("integration/fe-be")

    if target_phase == "H":
        expected_test = _expected_test_module(delivery_intent)
        if delivery_intent == "FULLSTACK":
            if "integration/fe-be" not in modules:
                raise SystemExit("阶段 H（联调验收）前需要先进入阶段 G 并启用 `integration/fe-be`")
            _require_ledger_complete(package_root, "integration/fe-be")
        elif delivery_intent == "FRONTEND_ONLY":
            if "frontend/static" not in modules:
                raise SystemExit("阶段 H（前端验收）前需要先启用 `frontend/static`")
            _require_ledger_complete(package_root, "frontend/static")
        elif delivery_intent == "BACKEND_ONLY":
            if "backend/implementation" not in modules:
                raise SystemExit("阶段 H（后端验收）前需要先启用 `backend/implementation`")
            _require_ledger_complete(package_root, "backend/implementation")
        modules.add(expected_test)
        if "meta/final-review" in modules:
            _require_ledger_complete(package_root, expected_test)

    return modules


def main() -> int:
    configure_utf8_io()
    parser = argparse.ArgumentParser(
        description="推进 HelloAgents v9 阶段（A-H）：更新 manifest 元信息，并按门禁自动生成对接/测试模块"
    )
    parser.add_argument("package", nargs="?", help="方案包目录或方案包名（不传则默认最新）")
    parser.add_argument("--path", default=".", help="项目根目录（默认当前目录）")
    parser.add_argument("--to", required=True, choices=list(PHASE_ORDER), help="目标阶段（A-H）")
    parser.add_argument("--enable", default="", help="额外启用模块（逗号分隔，如 frontend/static,backend/implementation）")
    parser.add_argument("--score", default="", help="需求评分（0-10）。进入阶段 E+ 前必须 >=9")
    parser.add_argument("--no-harden", action="store_true", help="只更新 manifest，不自动运行 harden")
    args = parser.parse_args()

    project_root = Path(args.path).resolve()
    package_root = resolve_package_path(project_root, args.package)
    manifest_path = package_root / "manifest.md"
    if not manifest_path.exists():
        raise SystemExit(f"缺少文件：{manifest_path}")

    manifest_text = read_text(manifest_path)
    meta = parse_manifest_meta(manifest_text)

    execution_master = (meta.get("execution_master") or "LEDGER_MASTER").strip()
    if execution_master != "LEDGER_MASTER":
        raise SystemExit(f"当前仅支持 `@execution_master=LEDGER_MASTER`，发现：{execution_master}")

    try:
        integration_profile = effective_integration_profile(meta)
        plan_topology = effective_plan_topology(meta)
        package_size_mode = effective_package_size_mode(meta)
    except ValueError as e:
        raise SystemExit(str(e))
    print(
        f"[i] meta: integration_profile={integration_profile} plan_topology={plan_topology} package_size_mode={package_size_mode}",
        file=sys.stderr,
    )

    delivery_intent = (meta.get("delivery_intent") or "FULLSTACK").strip()
    target_phase = normalize_phase(args.to, default="H")

    requirement_score = parse_requirement_score(meta.get("requirement_score"))
    if args.score.strip():
        requirement_score = parse_requirement_score(args.score.strip())

    modules = _current_enabled_modules(meta)
    modules |= {"data/schema-baseline", "data/interaction-model"}
    modules |= _parse_modules_csv(args.enable)

    modules = _apply_phase_gates(
        package_root=package_root,
        delivery_intent=delivery_intent,
        target_phase=target_phase,
        requirement_score=requirement_score,
        modules=modules,
    )

    updates = {
        "phase": target_phase,
        "enabled_task_modules": ",".join(_sort_modules(modules)),
    }
    if not (meta.get("integration_profile") or "").strip():
        updates["integration_profile"] = integration_profile
    if not (meta.get("plan_topology") or "").strip():
        updates["plan_topology"] = plan_topology
    if not (meta.get("package_size_mode") or "").strip():
        updates["package_size_mode"] = package_size_mode
    if requirement_score is not None:
        updates["requirement_score"] = _format_score(requirement_score)

    new_manifest_text = _upsert_manifest_meta(manifest_text, updates)
    write_text(manifest_path, new_manifest_text, overwrite=True)

    if not args.no_harden:
        scripts_dir = Path(__file__).resolve().parent
        harden_script = scripts_dir / "harden_package.py"
        subprocess.run(
            [sys.executable, str(harden_script), str(package_root), "--path", str(project_root)],
            cwd=str(scripts_dir),
            check=True,
        )

    print(str(package_root).replace("\\", "/"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
