#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from __future__ import annotations

import argparse
import csv
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

sys.dont_write_bytecode = True

from utils import (  # noqa: E402
    configure_utf8_io,
    default_enabled_modules,
    effective_integration_profile,
    effective_plan_topology,
    normalize_phase,
    parse_manifest_meta,
    parse_requirement_score,
    read_text,
    resolve_package_path,
)


DONE_STATES: Set[str] = {"DONE", "SKIPPED"}
RE_TASK_ID = re.compile(r"^L(?P<num>\d+)$", re.IGNORECASE)
DEPENDS_ON_PLACEHOLDERS: Set[str] = {"", "[?]", "TBD", "NONE"}
DEPENDS_ON_SPLIT_RE = re.compile(r"[|,]")

REQUIRED_LEDGER_COLUMNS: Set[str] = {
    "task_node_id",
    "ledger_id",
    "lane",
    "task_id",
    "traceId",
    "depends_on_ledgers",
    "upstream_freeze_refs",
    "write_scope",
    "deliverable_refs",
    "evidence_id",
    "state",
    "notes",
}

REQUIRED_TREE_EXPAND_COLUMNS: Set[str] = {
    "parent_task_node_id",
    "child_no",
    "notes",
    "deliverable_refs",
    "depends_on_ledgers",
    "upstream_freeze_refs",
}

SMART_SPLIT_RECOMMEND_MODES: Set[str] = {"heuristic", "prompt"}
SMART_SPLIT_PROFILES: Tuple[str, ...] = ("tight", "normal", "deep")
SMART_SPLIT_PROFILE_RECOMMENDED_RANGE: Dict[str, Tuple[int, int]] = {
    "tight": (2, 3),
    "normal": (3, 5),
    "deep": (5, 8),
}
SMART_SPLIT_PROFILE_DEFAULT_MAX_CHILDREN: Dict[str, int] = {
    "tight": 3,
    "normal": 5,
    "deep": 8,
}
PROMPT_SSOT_DEFAULT_REFS: Tuple[str, ...] = (
    "tracks/product/requirement-source.md",
    "tracks/product/prd.md",
    "tracks/data/schema-baseline.md",
    "tracks/data/interaction-model.md",
)


def _expected_test_module(delivery_intent: str) -> str:
    intent = (delivery_intent or "FULLSTACK").strip().upper()
    if intent == "FRONTEND_ONLY":
        return "test/frontend-acceptance"
    if intent == "BACKEND_ONLY":
        return "test/backend-acceptance"
    return "test/integration-acceptance"


EARLY_TEST_KEYS: Set[str] = {"test_frontend", "test_backend"}


def _module_title_zh(module: str, *, prototype_mode: str) -> str:
    titles = {
        "data/schema-baseline": "需求范围数据模型与 Schema 基线",
        "data/interaction-model": "数据交互业务模型",
        "ui/prototype": "UI 原型（独立原型）",
        "ui/frontend-prototype": "UI 原型（前端即原型）",
        "frontend/static": "前端实现（静态页/交互壳层）",
        "backend/implementation": "后端实现",
        "integration/fe-be": "前后端对接（契约/交付物/对齐任务）",
        "test/frontend-acceptance": "前端测试验收",
        "test/backend-acceptance": "后端测试验收",
        "test/integration-acceptance": "联调测试验收",
        "meta/final-review": "总验收审查（可选）",
    }
    if module == "ui":
        if prototype_mode == "SEPARATE":
            return titles["ui/prototype"]
        return titles["ui/frontend-prototype"]
    return titles.get(module, "")


def _ssot_stage_flags(package_root: Path) -> Dict[str, bool]:
    flags: Dict[str, bool] = {}
    flags["A"] = (package_root / "tracks" / "product" / "requirement-source.md").exists()

    try:
        prd = read_text(package_root / "tracks/product/prd.md")
        schema = read_text(package_root / "tracks/data/schema-baseline.md")
        model = read_text(package_root / "tracks/data/interaction-model.md")
    except Exception:
        flags["B"] = False
        flags["C"] = False
        flags["D"] = False
        return flags

    flags["B"] = "tracks/product/requirement-source.md" in prd
    flags["C"] = "tracks/product/requirement-source.md" in schema and "tracks/product/prd.md" in schema
    flags["D"] = "tracks/product/requirement-source.md" in model and "tracks/data/schema-baseline.md" in model
    return flags


def _ledger_complete(ledger_path: Path) -> bool:
    if not ledger_path.exists():
        return False
    with ledger_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        rows = list(reader)
    if not rows:
        return False
    for row in rows:
        state = (row.get("state") or "").strip().upper()
        if state not in DONE_STATES:
            return False
    return True


def _parse_modules_csv(raw: str) -> Set[str]:
    return {m.strip() for m in (raw or "").split(",") if m.strip()}


def _fallback_enabled_modules(meta: Dict[str, str]) -> Set[str]:
    delivery_intent = (meta.get("delivery_intent") or "FULLSTACK").strip()
    prototype_mode = (meta.get("prototype_mode") or "FRONTEND_AS_PROTOTYPE").strip()
    phase_raw = (meta.get("phase") or "").strip()
    phase = normalize_phase(phase_raw, default="A") if phase_raw else "A"

    raw = (meta.get("enabled_task_modules") or "auto").strip()
    if raw and raw != "auto":
        modules = _parse_modules_csv(raw)
        modules |= {"data/schema-baseline", "data/interaction-model"}
        return modules
    return set(default_enabled_modules(delivery_intent, prototype_mode, phase=phase))


def _format_checkbox(done: bool) -> str:
    return "x" if done else " "


def _module_ledger_path(module: str) -> Path:
    lane, name = module.split("/", 1)
    return Path("ledgers") / lane / name / "ledger.csv"


def _run_advance_phase(
    scripts_dir: Path, *, project_root: Path, package_root: Path, to_phase: str, score: str, enable: str
) -> None:
    cmd = [
        sys.executable,
        str(scripts_dir / "advance_phase.py"),
        str(package_root).replace("\\", "/"),
        "--path",
        str(project_root).replace("\\", "/"),
        "--to",
        to_phase,
    ]
    if score:
        cmd += ["--score", score]
    if enable:
        cmd += ["--enable", enable]
    subprocess.run(cmd, cwd=str(scripts_dir), check=True)


def _stage_view(
    *,
    ssot_done: int,
    score_ok: bool,
    stage2_done: bool,
    stage3_done: bool,
    final_review_enabled: bool,
    final_review_done: bool,
) -> List[Tuple[str, bool, str]]:
    stage1_done = ssot_done == 4 and score_ok
    stage4_done = final_review_enabled and final_review_done

    rows: List[Tuple[str, bool, str]] = [
        ("阶段1", stage1_done, "SSOT 前置条件（引用链 + 需求评分门禁）"),
        ("阶段2", stage2_done, "可选实现模块（UI/前端/后端）生成与执行"),
        ("阶段3", stage3_done, "对接/测试验收（按 intent）"),
    ]
    if final_review_enabled:
        rows.append(("阶段4", stage4_done, "总验收审查（可选）"))
    return rows


def _select_to_phase(selections: Set[str], *, current_phase: str) -> str:
    if selections & {"integration"}:
        return "G"
    if selections & EARLY_TEST_KEYS:
        if current_phase in {"A", "B", "C", "D", "E"}:
            return "F"
        return current_phase
    if selections & {"test", "final_review"}:
        return "H"
    if current_phase in {"A", "B", "C", "D"}:
        return "E"
    if current_phase in {"E", "F"}:
        return current_phase
    raise SystemExit(f"当前 @phase={current_phase}，不建议再回到阶段2启用实现模块：请在新方案包中进行，或先回退阶段。")


def _template_dir() -> Path:
    return Path(__file__).resolve().parent.parent / "helloagents-templates"


def _read_csv_dicts(path: Path) -> Tuple[List[str], List[Dict[str, str]]]:
    if not path.exists():
        raise SystemExit(f"缺少文件：{path.as_posix()}")
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        header = list(reader.fieldnames or [])
        rows = [dict(r) for r in reader]
    return header, rows


def _split_depends_on_tokens(raw: str) -> List[str]:
    tokens: List[str] = []
    for part in DEPENDS_ON_SPLIT_RE.split((raw or "").strip()):
        token = (part or "").strip()
        if not token or token.upper() in DEPENDS_ON_PLACEHOLDERS:
            continue
        tokens.append(token)
    return tokens


def _collect_ledger_deps_snapshot(
    *,
    package_root: Path,
    enabled_modules: Set[str],
    preview_rows_by_ledger_rel: Optional[Dict[str, List[Dict[str, str]]]] = None,
) -> Tuple[List[str], Dict[str, Set[str]], List[str], Set[str]]:
    ledger_ids: List[str] = []
    ledger_deps: Dict[str, Set[str]] = {}
    duplicate_token_samples: List[str] = []
    self_dep_ledgers: Set[str] = set()

    for module in sorted(enabled_modules):
        ledger_rel = str(_module_ledger_path(module)).replace("\\", "/")
        ledger_path = package_root / ledger_rel
        rows: List[Dict[str, str]] = []
        if preview_rows_by_ledger_rel and ledger_rel in preview_rows_by_ledger_rel:
            rows = preview_rows_by_ledger_rel[ledger_rel]
        elif ledger_path.exists():
            _, rows = _read_csv_dicts(ledger_path)
        else:
            continue

        ledger_ids.append(module)
        deps_union: Set[str] = set()
        for row in rows:
            raw_deps = (row.get("depends_on_ledgers") or "").strip()
            tokens = _split_depends_on_tokens(raw_deps)
            deps_union.update(tokens)
            if len(tokens) != len(set(tokens)) and len(duplicate_token_samples) < 3:
                task_id = (row.get("task_id") or "[?]").strip() or "[?]"
                task_node_id = (row.get("task_node_id") or "[?]").strip() or "[?]"
                duplicate_token_samples.append(
                    f"ledger={module} task_id={task_id} task_node_id={task_node_id} depends_on_ledgers={raw_deps or '[?]'}"
                )
        ledger_deps[module] = deps_union
        if module in deps_union:
            self_dep_ledgers.add(module)

    return ledger_ids, ledger_deps, duplicate_token_samples, self_dep_ledgers


def _transitive_redundant_edges(ledger_deps: Dict[str, Set[str]]) -> Dict[str, Dict[str, str]]:
    # 冗余定义：若 A->B 且 B->C，同时存在 A->C，则 A->C 可视为冗余（witness=A->B->C）。
    redundant: Dict[str, Dict[str, str]] = {}
    for a, deps_a in ledger_deps.items():
        for b in deps_a:
            deps_b = ledger_deps.get(b)
            if not deps_b:
                continue
            for c in deps_b:
                if c == b or c == a:
                    continue
                if c not in deps_a:
                    continue
                redundant.setdefault(a, {}).setdefault(c, b)
    return redundant


def _print_depends_on_redundancy_hints(
    *,
    package_root: Path,
    enabled_modules: Set[str],
    preview_rows_by_ledger_rel: Optional[Dict[str, List[Dict[str, str]]]] = None,
) -> None:
    ledger_ids, ledger_deps, duplicate_samples, self_dep_ledgers = _collect_ledger_deps_snapshot(
        package_root=package_root,
        enabled_modules=enabled_modules,
        preview_rows_by_ledger_rel=preview_rows_by_ledger_rel,
    )
    redundant = _transitive_redundant_edges(ledger_deps)
    if not self_dep_ledgers and not redundant and not duplicate_samples:
        return

    print("[!] hint: depends_on_ledgers 依赖冗余提示（reflexive chaining，不自动改写）")

    if self_dep_ledgers:
        items = ", ".join([f"`{x}`" for x in sorted(self_dep_ledgers)])
        print(f"- 自依赖（count={len(self_dep_ledgers)}）：{items}")

    if redundant:
        edge_count = sum(len(v) for v in redundant.values())
        print(f"- 传递冗余：可移除依赖建议（ledger_count={len(redundant)} edge_count={edge_count}）")
        for a in sorted(redundant.keys()):
            removable = ", ".join([f"`{c}`" for c in sorted(redundant[a].keys())])
            print(f"  - `{a}`: remove {removable}")
        witness: List[str] = []
        for a in sorted(redundant.keys()):
            for c in sorted(redundant[a].keys()):
                b = redundant[a][c]
                witness.append(f"{a}->{c} witness={a}->{b}->{c}")
        if witness:
            print("- witness 示例（最多 3 条）")
            for sample in witness[:3]:
                print(f"  - {sample}")

    if duplicate_samples:
        print(f"- 重复依赖 token（去重后发生变化）示例（最多 {len(duplicate_samples)} 条）")
        for sample in duplicate_samples:
            print(f"  - {sample}")

    print("")


def _max_task_id_num(rows: List[Dict[str, str]]) -> int:
    max_num = 0
    for row in rows:
        task_id = (row.get("task_id") or "").strip()
        m = RE_TASK_ID.match(task_id)
        if not m:
            continue
        max_num = max(max_num, int(m.group("num") or "0"))
    return max_num


def _load_tree_expand_template(template_name: str) -> List[Dict[str, str]]:
    template_path = _template_dir() / template_name
    header, rows = _read_csv_dicts(template_path)
    missing = sorted([c for c in REQUIRED_TREE_EXPAND_COLUMNS if c not in {h.strip() for h in header}])
    if missing:
        raise SystemExit(
            f"展开模板缺少列：{template_name}（missing={', '.join(missing)}）"
        )
    if not rows:
        raise SystemExit(f"展开模板为空：{template_name}")
    return rows


def _expand_targets_from_arg(
    value: str, *, meta: Dict[str, str], enabled_modules: Set[str]
) -> List[Tuple[str, str]]:
    v = (value or "").strip().lower()
    integration_profile = effective_integration_profile(meta)
    prototype_mode = (meta.get("prototype_mode") or "FRONTEND_AS_PROTOTYPE").strip()

    def integration_template() -> str:
        return (
            "tree-expand-integration-fe-be-minimal-template.csv"
            if integration_profile == "MINIMAL_REQUIRED"
            else "tree-expand-integration-fe-be-template.csv"
        )

    targets: List[Tuple[str, str]] = []

    if v == "integration":
        if "integration/contract-freeze" in enabled_modules:
            targets.append(("integration/contract-freeze", "tree-expand-integration-contract-freeze-template.csv"))
        if "integration/fe-be" in enabled_modules:
            targets.append(("integration/fe-be", integration_template()))
        if not targets:
            raise SystemExit("当前未启用任何 `integration/*` 模块：无法 expand-tree integration。")
    elif v == "frontend":
        targets.append(("frontend/static", "tree-expand-frontend-static-template.csv"))
    elif v == "backend":
        targets.append(("backend/implementation", "tree-expand-backend-implementation-template.csv"))
    elif v == "ui":
        if prototype_mode == "SKIP":
            raise SystemExit("`@prototype_mode=SKIP` 不允许 expand-tree ui。")
        if prototype_mode == "SEPARATE":
            targets.append(("ui/prototype", "tree-expand-ui-prototype-template.csv"))
        else:
            targets.append(("ui/frontend-prototype", "tree-expand-ui-frontend-prototype-template.csv"))
    elif v == "test_frontend":
        targets.append(("test/frontend-acceptance", "tree-expand-test-frontend-acceptance-template.csv"))
    elif v == "test_backend":
        targets.append(("test/backend-acceptance", "tree-expand-test-backend-acceptance-template.csv"))
    elif v == "test_integration":
        targets.append(("test/integration-acceptance", "tree-expand-test-integration-acceptance-template.csv"))
    elif v == "test":
        for m in ["test/frontend-acceptance", "test/backend-acceptance", "test/integration-acceptance"]:
            if m in enabled_modules:
                if m == "test/frontend-acceptance":
                    targets.append((m, "tree-expand-test-frontend-acceptance-template.csv"))
                elif m == "test/backend-acceptance":
                    targets.append((m, "tree-expand-test-backend-acceptance-template.csv"))
                else:
                    targets.append((m, "tree-expand-test-integration-acceptance-template.csv"))
        if not targets:
            raise SystemExit("当前未启用任何 `test/*-acceptance` 模块：无法 expand-tree test。")
    elif v == "final_review":
        targets.append(("meta/final-review", "tree-expand-meta-final-review-template.csv"))
    elif v == "all":
        if "data/schema-baseline" in enabled_modules:
            targets.append(("data/schema-baseline", "tree-expand-data-schema-baseline-template.csv"))
        if "data/interaction-model" in enabled_modules:
            targets.append(("data/interaction-model", "tree-expand-data-interaction-model-template.csv"))
        if "integration/contract-freeze" in enabled_modules:
            targets.append(("integration/contract-freeze", "tree-expand-integration-contract-freeze-template.csv"))
        if "integration/fe-be" in enabled_modules:
            targets.append(("integration/fe-be", integration_template()))
        if "frontend/static" in enabled_modules:
            targets.append(("frontend/static", "tree-expand-frontend-static-template.csv"))
        if "backend/implementation" in enabled_modules:
            targets.append(("backend/implementation", "tree-expand-backend-implementation-template.csv"))
        if "ui/prototype" in enabled_modules or "ui/frontend-prototype" in enabled_modules:
            if prototype_mode == "SKIP":
                pass
            elif prototype_mode == "SEPARATE":
                targets.append(("ui/prototype", "tree-expand-ui-prototype-template.csv"))
            else:
                targets.append(("ui/frontend-prototype", "tree-expand-ui-frontend-prototype-template.csv"))
        for m in ["test/frontend-acceptance", "test/backend-acceptance", "test/integration-acceptance"]:
            if m in enabled_modules:
                if m == "test/frontend-acceptance":
                    targets.append((m, "tree-expand-test-frontend-acceptance-template.csv"))
                elif m == "test/backend-acceptance":
                    targets.append((m, "tree-expand-test-backend-acceptance-template.csv"))
                else:
                    targets.append((m, "tree-expand-test-integration-acceptance-template.csv"))
        if "meta/final-review" in enabled_modules:
            targets.append(("meta/final-review", "tree-expand-meta-final-review-template.csv"))
        if not targets:
            raise SystemExit("当前无可展开模块：请先启用 integration/frontend/backend/ui/test/final_review 模块。")
    else:
        raise SystemExit(f"未知 --expand-tree 值：{value}")

    return targets


def _plan_expand_tree_for_ledger(
    *,
    ledger_path: Path,
    template_rows: List[Dict[str, str]],
    apply: bool,
) -> Tuple[List[str], List[Dict[str, str]], List[str]]:
    header, rows = _read_csv_dicts(ledger_path)
    missing = sorted([c for c in REQUIRED_LEDGER_COLUMNS if c not in {h.strip() for h in header}])
    if missing:
        raise SystemExit(
            f"目标台账缺少列：{ledger_path.as_posix()}（missing={', '.join(missing)}）"
        )
    if not rows:
        raise SystemExit(f"目标台账为空：{ledger_path.as_posix()}")

    task_node_to_index: Dict[str, int] = {}
    existing_task_node_ids: Set[str] = set()
    existing_task_ids: Set[str] = set()
    for idx, row in enumerate(rows):
        task_node_id = (row.get("task_node_id") or "").strip()
        if not task_node_id:
            raise SystemExit(f"task_node_id 为空：{ledger_path.as_posix()}（row={idx+2}）")
        if task_node_id in task_node_to_index:
            raise SystemExit(f"task_node_id 重复：{task_node_id}（{ledger_path.as_posix()}）")
        task_node_to_index[task_node_id] = idx
        existing_task_node_ids.add(task_node_id)
        task_id = (row.get("task_id") or "").strip()
        if task_id:
            existing_task_ids.add(task_id)

    # template -> parent groups
    parent_to_children: Dict[str, List[Tuple[int, Dict[str, str]]]] = {}
    seen_child: Set[Tuple[str, int]] = set()
    for trow in template_rows:
        parent = (trow.get("parent_task_node_id") or "").strip()
        child_no_raw = (trow.get("child_no") or "").strip()
        notes = (trow.get("notes") or "").strip()
        if not parent:
            raise SystemExit(f"展开模板 parent_task_node_id 为空（ledger={ledger_path.as_posix()})")
        try:
            child_no = int(child_no_raw)
        except ValueError as e:
            raise SystemExit(f"展开模板 child_no 非整数：{parent} -> {child_no_raw}") from e
        if child_no <= 0:
            raise SystemExit(f"展开模板 child_no 必须为正整数：{parent} -> {child_no}")
        if not notes:
            raise SystemExit(f"展开模板 notes 为空：{parent} -> {child_no}")
        key = (parent, child_no)
        if key in seen_child:
            raise SystemExit(f"展开模板 child_no 重复：{parent} -> {child_no}")
        seen_child.add(key)
        parent_to_children.setdefault(parent, []).append((child_no, trow))

    planned: List[Tuple[int, int, str, List[Dict[str, str]], List[str]]] = []
    missing_parents: List[str] = []
    for parent, children in parent_to_children.items():
        if parent not in task_node_to_index:
            missing_parents.append(parent)
            continue
        parent_index = task_node_to_index[parent]
        parent_row = rows[parent_index]

        insertion_index = parent_index + 1
        while insertion_index < len(rows):
            nxt = (rows[insertion_index].get("task_node_id") or "").strip()
            if nxt.startswith(parent + "."):
                insertion_index += 1
                continue
            break

        new_rows: List[Dict[str, str]] = []
        new_task_node_ids: List[str] = []
        for child_no, trow in sorted(children, key=lambda x: x[0]):
            child_task_node_id = f"{parent}.{child_no}"
            if child_task_node_id in existing_task_node_ids:
                continue

            def inherit_or_template(key: str) -> str:
                v = (trow.get(key) or "").strip()
                if v:
                    return v
                return (parent_row.get(key) or "").strip()

            multi_placeholders = {"", "[?]", "TBD"}

            def merge_parent_then_template(key: str, *, placeholders: Set[str]) -> str:
                parent_raw = (parent_row.get(key) or "").strip()
                template_raw = (trow.get(key) or "").strip()
                out: List[str] = []
                seen: Set[str] = set()
                blocked = {str(x).strip().upper() for x in (placeholders or set()) if str(x).strip()}
                for raw in [parent_raw, template_raw]:
                    for part in re.split(r"[|,]", raw or ""):
                        token = (part or "").strip()
                        if not token:
                            continue
                        if token.upper() in blocked:
                            continue
                        if token in seen:
                            continue
                        seen.add(token)
                        out.append(token)
                if out:
                    return "|".join(out)
                return inherit_or_template(key)

            new_row: Dict[str, str] = {col: "" for col in header}
            new_row["task_node_id"] = child_task_node_id
            new_row["ledger_id"] = (parent_row.get("ledger_id") or "").strip()
            new_row["lane"] = (parent_row.get("lane") or "").strip()
            new_row["task_id"] = ""  # 之后统一分配（保持插入顺序稳定）
            new_row["traceId"] = (parent_row.get("traceId") or "").strip() or "[?]"
            new_row["depends_on_ledgers"] = merge_parent_then_template(
                "depends_on_ledgers", placeholders=DEPENDS_ON_PLACEHOLDERS
            )
            new_row["upstream_freeze_refs"] = merge_parent_then_template(
                "upstream_freeze_refs", placeholders=multi_placeholders
            )
            new_row["write_scope"] = inherit_or_template("write_scope") or "[?]"
            new_row["deliverable_refs"] = merge_parent_then_template("deliverable_refs", placeholders=multi_placeholders)
            new_row["evidence_id"] = inherit_or_template("evidence_id") or "[?]"
            parent_state = (parent_row.get("state") or "").strip().upper()
            new_row["state"] = parent_state if parent_state in DONE_STATES else "TODO"
            new_row["notes"] = (trow.get("notes") or "").strip()

            new_rows.append(new_row)
            new_task_node_ids.append(child_task_node_id)
            existing_task_node_ids.add(child_task_node_id)

        if new_rows:
            planned.append((insertion_index, parent_index, parent, new_rows, new_task_node_ids))

    # 按“实际插入顺序”分配 task_id（不重写已有行）
    planned_sorted = sorted(planned, key=lambda x: (x[0], x[1]))
    next_num = _max_task_id_num(rows)
    for _, _, _, new_rows, _ in planned_sorted:
        for row in new_rows:
            while True:
                next_num += 1
                candidate = f"L{next_num:03d}"
                if candidate in existing_task_ids:
                    continue
                existing_task_ids.add(candidate)
                row["task_id"] = candidate
                break

    new_task_node_ids_in_order: List[str] = []
    audit_lines: List[str] = []
    if missing_parents:
        preview_limit = 8
        preview = missing_parents[:preview_limit]
        suffix = "" if len(missing_parents) <= preview_limit else f", ...(+{len(missing_parents) - preview_limit})"
        audit_lines.append(
            "[!] warning: 展开模板包含的父节点在目标台账不存在，已跳过："
            f"{', '.join(preview)}{suffix}"
        )
    for insertion_index, parent_index, parent, new_rows, new_ids in planned_sorted:
        new_task_node_ids_in_order.extend(new_ids)
        row_no = parent_index + 2  # 1 header + 1-based rows
        audit_lines.append(
            f"- parent=`{parent}`（row={row_no}） -> insert_at_row={insertion_index + 2}（新增 {len(new_rows)} 行）"
        )

    if apply and planned_sorted:
        # 写入时必须保持插入位置稳定：用降序索引插入，避免位移影响后续索引
        planned_desc = sorted(planned_sorted, key=lambda x: x[0], reverse=True)
        for insertion_index, _, _, new_rows, _ in planned_desc:
            rows[insertion_index:insertion_index] = new_rows

    return new_task_node_ids_in_order, rows, audit_lines


def _collect_ledger_paths(package_root: Path) -> List[Path]:
    ledgers_root = package_root / "ledgers"
    if not ledgers_root.exists():
        return []
    return sorted([p for p in ledgers_root.rglob("ledger.csv") if p.is_file()])


def _heuristic_child_notes(parent_notes: str, *, max_children: int) -> List[str]:
    base = (parent_notes or "").strip()
    parts = [p.strip(" -：:；;，,。") for p in re.split(r"[\n；;。!！?？]+", base) if p.strip()]
    uniq: List[str] = []
    seen: Set[str] = set()
    for item in parts:
        if len(item) < 2 or item in seen:
            continue
        seen.add(item)
        uniq.append(item)
    fallback = [
        "梳理父任务边界与输入输出",
        "落地核心改动并补齐关联项",
        "回写交付物与证据链路",
    ]
    if len(uniq) < 2:
        uniq = fallback
    return uniq[:max_children]


def _split_multi_values(raw: str) -> List[str]:
    parts = re.split(r"[|,\n\r]+", raw or "")
    return [p.strip() for p in parts if p.strip()]


def _normalize_rel_ref(raw: str) -> str:
    value = (raw or "").strip().replace("\\", "/")
    value = value.lstrip("./")
    return value


def _dedup_keep_order(items: List[str]) -> List[str]:
    out: List[str] = []
    seen: Set[str] = set()
    for item in items:
        if not item or item in seen:
            continue
        seen.add(item)
        out.append(item)
    return out


def _extract_markdown_focus_lines(text: str, *, limit: int = 120) -> List[str]:
    lines: List[str] = []
    for raw in (text or "").splitlines():
        line = (raw or "").strip()
        if not line or line.startswith("<!--"):
            continue
        if line.startswith("#"):
            line = line.lstrip("#").strip()
        else:
            line = re.sub(r"^[-*+]\s+", "", line)
            line = re.sub(r"^\d+[.)]\s+", "", line)
        if "|" in line and line.count("|") >= 2:
            continue
        line = re.sub(r"`([^`]+)`", r"\1", line)
        line = re.sub(r"\s+", " ", line).strip(" -：:；;，,。")
        if len(line) < 4:
            continue
        if len(line) > limit:
            line = line[:limit].rstrip() + "…"
        lines.append(line)
    return _dedup_keep_order(lines)


def _build_prompt_keywords(parent_row: Dict[str, str]) -> List[str]:
    seed = " ".join(
        [
            parent_row.get("notes") or "",
            parent_row.get("ledger_id") or "",
            parent_row.get("lane") or "",
            parent_row.get("traceId") or "",
            parent_row.get("deliverable_refs") or "",
            parent_row.get("upstream_freeze_refs") or "",
        ]
    )
    stop_words = {
        "tracks",
        "data",
        "product",
        "schema",
        "baseline",
        "interaction",
        "model",
        "todo",
        "done",
        "task",
        "node",
        "id",
        "ledger",
        "write",
        "scope",
        "notes",
        "state",
    }
    keywords: List[str] = []
    seen: Set[str] = set()
    for token in re.findall(r"[A-Za-z][A-Za-z0-9_-]{2,}|[\u4e00-\u9fff]{2,}", seed):
        low = token.lower()
        if low in stop_words or low in seen:
            continue
        seen.add(low)
        keywords.append(token)
        if len(keywords) >= 24:
            break
    return keywords


def _line_relevance_score(line: str, keywords: List[str]) -> int:
    if not line:
        return 0
    score = 0
    lower = line.lower()
    for kw in keywords:
        if re.search(r"[\u4e00-\u9fff]", kw):
            if kw in line:
                score += 2
        else:
            if kw.lower() in lower:
                score += 1
    return score


def _collect_prompt_source_paths(*, package_root: Path, parent_row: Dict[str, str]) -> List[str]:
    refs: List[str] = []
    for raw in _split_multi_values(parent_row.get("upstream_freeze_refs") or ""):
        ref = _normalize_rel_ref(raw)
        if ref.startswith("tracks/") and (package_root / ref).is_file():
            refs.append(ref)
    for ref in PROMPT_SSOT_DEFAULT_REFS:
        if (package_root / ref).is_file():
            refs.append(ref)
    return _dedup_keep_order(refs)


def _build_prompt_notes_from_ssot(
    *,
    package_root: Path,
    parent_row: Dict[str, str],
    max_children: int,
) -> List[Dict[str, str]]:
    source_paths = _collect_prompt_source_paths(package_root=package_root, parent_row=parent_row)
    if not source_paths:
        raise SystemExit("`--recommend prompt` 未找到可读取的 SSOT 文档（tracks/product|tracks/data）。")

    context_lines: Dict[str, List[str]] = {}
    for rel in source_paths:
        text = read_text(package_root / rel)
        lines = _extract_markdown_focus_lines(text)
        if lines:
            context_lines[rel] = lines
    if not context_lines:
        raise SystemExit("`--recommend prompt` 未从 SSOT 提取到可用于推理的内容。")

    keywords = _build_prompt_keywords(parent_row)
    candidates: List[Tuple[int, int, str, str]] = []
    for rel in source_paths:
        lines = context_lines.get(rel, [])
        for idx, line in enumerate(lines[:40]):
            score = _line_relevance_score(line, keywords)
            if keywords and score <= 0:
                continue
            candidates.append((score, idx, rel, line))

    if len(candidates) < 2:
        for rel in source_paths:
            lines = context_lines.get(rel, [])
            for idx, line in enumerate(lines[:3]):
                candidates.append((0, idx, rel, line))

    if len(candidates) < 2:
        raise SystemExit("提示词规则拆分结果不足 2 条子任务，已按 No Silent Fallbacks 阻断。")

    lane = (parent_row.get("lane") or "").strip().lower()
    lane_focus = {
        "frontend": "前端交互与状态口径",
        "backend": "后端接口与领域逻辑",
        "integration": "前后端映射与联调约束",
        "test": "验收步骤与证据链路",
        "ui": "原型交互与展示规范",
        "data": "数据模型与流转约束",
        "meta": "发布裁决与回收项",
    }.get(lane, "任务边界与交付口径")

    parent_refs = [_normalize_rel_ref(x) for x in _split_multi_values(parent_row.get("upstream_freeze_refs") or "")]
    parent_refs = [x for x in parent_refs if x]

    ordered = sorted(candidates, key=lambda x: (-x[0], x[1], x[2], len(x[3])))
    seen_notes: Set[str] = set()
    children: List[Dict[str, str]] = []
    for _, _, rel, line in ordered:
        summary = line
        if len(summary) > 52:
            summary = summary[:52].rstrip() + "…"
        note = f"对齐 {rel} 的“{summary}”，拆分并落地 {lane_focus}。"
        if note in seen_notes:
            continue
        seen_notes.add(note)
        refs = _dedup_keep_order([rel] + parent_refs)
        children.append(
            {
                "notes": note,
                "deliverable_refs": (parent_row.get("deliverable_refs") or "").strip(),
                "depends_on_ledgers": (parent_row.get("depends_on_ledgers") or "").strip(),
                "upstream_freeze_refs": "|".join(refs),
            }
        )
        if len(children) >= max_children:
            break

    if len(children) < 2:
        raise SystemExit("提示词规则拆分结果不足 2 条子任务，已按 No Silent Fallbacks 阻断。")
    return children


def _recommend_children_by_prompt_rules(
    *,
    parent_row: Dict[str, str],
    max_children: int,
) -> List[Dict[str, str]]:
    notes_list = _heuristic_child_notes((parent_row.get("notes") or "").strip(), max_children=max_children)
    children: List[Dict[str, str]] = []
    for note in notes_list:
        children.append(
            {
                "notes": note,
                "deliverable_refs": (parent_row.get("deliverable_refs") or "").strip(),
                "depends_on_ledgers": (parent_row.get("depends_on_ledgers") or "").strip(),
                "upstream_freeze_refs": (parent_row.get("upstream_freeze_refs") or "").strip(),
            }
        )
    if len(children) < 2:
        raise SystemExit("提示词规则拆分结果不足 2 条子任务，已按 No Silent Fallbacks 阻断。")
    return children[:max_children]


def _find_parent_row_for_smart_split(
    *, package_root: Path, parent_task_node_id: str
) -> Tuple[Path, List[str], Dict[str, str]]:
    found: List[Tuple[Path, List[str], Dict[str, str]]] = []
    for ledger_path in _collect_ledger_paths(package_root):
        header, rows = _read_csv_dicts(ledger_path)
        for row in rows:
            if (row.get("task_node_id") or "").strip() == parent_task_node_id:
                found.append((ledger_path, header, row))
    if not found:
        raise SystemExit(f"未找到父节点：{parent_task_node_id}")
    if len(found) > 1:
        paths = ", ".join([str(p[0]).replace("\\", "/") for p in found])
        raise SystemExit(f"父节点不唯一（跨台账冲突）：{parent_task_node_id} -> {paths}")
    return found[0]


def _build_smart_split_template_rows(
    *,
    package_root: Path,
    parent_task_node_id: str,
    parent_row: Dict[str, str],
    recommend_mode: str,
    max_children: int,
) -> List[Dict[str, str]]:
    if recommend_mode not in SMART_SPLIT_RECOMMEND_MODES:
        allowed = ",".join(sorted(SMART_SPLIT_RECOMMEND_MODES))
        raise SystemExit(f"未知 --recommend：{recommend_mode}（仅支持 {allowed}）")
    if recommend_mode == "prompt":
        children = _build_prompt_notes_from_ssot(
            package_root=package_root,
            parent_row=parent_row,
            max_children=max_children,
        )
    else:
        children = _recommend_children_by_prompt_rules(
            parent_row=parent_row,
            max_children=max_children,
        )

    rows: List[Dict[str, str]] = []
    for idx, child in enumerate(children, start=1):
        rows.append(
            {
                "parent_task_node_id": parent_task_node_id,
                "child_no": str(idx),
                "notes": (child.get("notes") or "").strip(),
                "deliverable_refs": (child.get("deliverable_refs") or "").strip(),
                "depends_on_ledgers": (child.get("depends_on_ledgers") or "").strip(),
                "upstream_freeze_refs": (child.get("upstream_freeze_refs") or "").strip(),
            }
        )
    if not rows:
        raise SystemExit("智能拆分未生成任何子任务。")
    return rows


def _run_harden(*, scripts_dir: Path, project_root: Path, package_root: Path) -> None:
    subprocess.run(
        [
            sys.executable,
            str(scripts_dir / "harden_package.py"),
            str(package_root).replace("\\", "/"),
            "--path",
            str(project_root).replace("\\", "/"),
        ],
        cwd=str(scripts_dir),
        check=True,
    )


def _write_ledger_csv(path: Path, *, header: List[str], rows: List[Dict[str, str]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=header, extrasaction="ignore", lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def _backup_file(path: Path) -> Path:
    ts = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    backup = path.with_name(path.name + f".bak.{ts}")
    backup.write_bytes(path.read_bytes())
    return backup


def _confirm_apply(*, yes: bool, prompt: str) -> None:
    if yes:
        return
    if not sys.stdin.isatty():
        raise SystemExit("非交互环境下必须提供 `--yes` 才能执行写入（避免脚本卡死）。")
    answer = input(prompt).strip().lower()
    if answer not in {"y", "yes"}:
        raise SystemExit("已取消写入。")


def main() -> int:
    configure_utf8_io()
    parser = argparse.ArgumentParser(
        description="继续推进 HelloAgents v9 方案包：自动识别阶段并给出可选项；可用 --apply 一键执行"
    )
    parser.add_argument("package", nargs="?", help="方案包目录或方案包名（不传则默认最新）")
    parser.add_argument("--path", default=".", help="项目根目录（默认当前目录）")
    parser.add_argument(
        "--select",
        default="",
        help="多选：ui,frontend,backend,test_frontend,test_backend,integration,test,final_review（逗号分隔）。不传则只展示建议。",
    )
    parser.add_argument(
        "--expand-tree",
        default="",
        help="TREE 模式下展开细粒度任务：integration,frontend,backend,ui,test_frontend,test_backend,test_integration,test,final_review,all（默认 dry-run；配合 --apply 才写入）",
    )
    parser.add_argument(
        "--smart-split-tree",
        default="",
        help="TREE 模式下按父节点 task_node_id 智能拆分二级子任务（默认 dry-run；配合 --apply 才写入）。",
    )
    parser.add_argument(
        "--recommend",
        default="heuristic",
        help="`--smart-split-tree` 推荐来源：heuristic|prompt（prompt 会读取 SSOT 真相源推理拆分；默认 heuristic）。",
    )
    parser.add_argument(
        "--split-profile",
        default="tight",
        help="`--smart-split-tree` 拆分粒度档位：tight(2-3)|normal(3-5)|deep(5-8)（默认 tight；用于决定 --max-children 默认值）。",
    )
    parser.add_argument(
        "--max-children",
        type=int,
        default=None,
        help="`--smart-split-tree` 子任务数量上限（默认由 --split-profile 决定：tight=3, normal=5, deep=8；范围 2-20）。",
    )
    parser.add_argument("--yes", action="store_true", help="配合 --apply 跳过交互确认（用于 CI/无 TTY）")
    parser.add_argument("--score", default="", help="需求评分（0-10）。阶段 E+ 门禁需 >=9；仅在 --apply 时写入。")
    parser.add_argument(
        "--apply",
        action="store_true",
        help="有副作用：对 --select 自动调用 advance_phase 并 harden；对 --expand-tree/--smart-split-tree 写入 ledger 并 harden。",
    )
    parser.add_argument("--show-stage4", action="store_true", help="展示阶段4（默认仅在已启用或显式选择时展示）")
    args = parser.parse_args()

    project_root = Path(args.path).resolve()
    package_root = resolve_package_path(project_root, args.package)
    manifest_path = package_root / "manifest.md"
    if not manifest_path.exists():
        raise SystemExit(f"缺少文件：{manifest_path}")

    meta = parse_manifest_meta(read_text(manifest_path))
    execution_master = (meta.get("execution_master") or "LEDGER_MASTER").strip()
    if execution_master != "LEDGER_MASTER":
        raise SystemExit(f"当前仅支持 `@execution_master=LEDGER_MASTER`，发现：{execution_master}")
    delivery_intent = (meta.get("delivery_intent") or "FULLSTACK").strip()
    prototype_mode = (meta.get("prototype_mode") or "FRONTEND_AS_PROTOTYPE").strip()
    phase_raw = (meta.get("phase") or "").strip()
    phase = normalize_phase(phase_raw, default="A") if phase_raw else "A"
    requirement_score_raw = (meta.get("requirement_score") or "").strip()
    requirement_score = parse_requirement_score(requirement_score_raw)
    score_ok = requirement_score is not None and requirement_score >= 9

    enabled_modules = _fallback_enabled_modules(meta)
    expected_test = _expected_test_module(delivery_intent)

    expand_tree_raw = (args.expand_tree or "").strip()
    if expand_tree_raw:
        if args.select.strip():
            raise SystemExit("不允许同时使用 `--select` 与 `--expand-tree`。")
        plan_topology = effective_plan_topology(meta)
        if plan_topology != "TREE":
            raise SystemExit(f"仅 `@plan_topology=TREE` 支持 --expand-tree，当前：{plan_topology}")

        targets = _expand_targets_from_arg(expand_tree_raw, meta=meta, enabled_modules=enabled_modules)
        scripts_dir = Path(__file__).resolve().parent
        template_dir = _template_dir()

        ledger_changes: List[Tuple[str, str, List[str], List[Dict[str, str]], List[str], List[str]]] = []
        # (module, ledger_rel, header, rows_after_apply_or_preview, new_ids, audit_lines)
        for module, template_name in targets:
            ledger_rel = str(_module_ledger_path(module)).replace("\\", "/")
            ledger_path = package_root / ledger_rel
            if not ledger_path.exists():
                raise SystemExit(f"目标台账不存在（请先启用模块并 harden 生成）：{ledger_rel}")
            template_rows = _load_tree_expand_template(template_name)
            header, _ = _read_csv_dicts(ledger_path)
            new_ids, rows_after, audit_lines = _plan_expand_tree_for_ledger(
                ledger_path=ledger_path,
                template_rows=template_rows,
                apply=args.apply,
            )
            ledger_changes.append((module, ledger_rel, header, rows_after, new_ids, audit_lines, [template_name]))

        print(f"方案包：{package_root.as_posix()}")
        print(f"- @plan_topology: TREE")
        print(f"- --expand-tree: {expand_tree_raw}")
        print("")
        total_new = sum(len(ids) for _, _, _, _, ids, _, _ in ledger_changes)
        if total_new == 0:
            print("（无变更）所有目标台账均已展开或无可新增子节点。")
            warned = False
            for module, ledger_rel, _, _, _, audit_lines, template_names in ledger_changes:
                if not audit_lines:
                    continue
                if not warned:
                    print("")
                    print("提示/警告：")
                    warned = True
                print(f"- ledger: `{ledger_rel}`（module=`{module}` template=`{','.join(template_names)}`）")
                for line in audit_lines:
                    print(f"  {line}")
            return 0

        print("计划变更摘要（dry-run 预览）")
        for module, ledger_rel, _, _, new_ids, audit_lines, template_names in ledger_changes:
            if not new_ids:
                continue
            print(f"- ledger: `{ledger_rel}`（module=`{module}` template=`{','.join(template_names)}`）")
            print(f"  - 新增行数：{len(new_ids)}")
            print(f"  - 新增 task_node_id：{', '.join(new_ids)}")
            for line in audit_lines:
                print(f"  {line}")
        print("")

        preview_rows = {ledger_rel: rows_after for _, ledger_rel, _, rows_after, _, _, _ in ledger_changes}
        _print_depends_on_redundancy_hints(
            package_root=package_root,
            enabled_modules=enabled_modules,
            preview_rows_by_ledger_rel=preview_rows,
        )
        if not args.apply:
            print("如需写入，请追加 `--apply`（建议在自动化环境加 `--yes`）。")
            return 0

        _confirm_apply(yes=bool(args.yes), prompt="确认写入到 ledger.csv 并刷新 harden？输入 yes 继续：")

        # apply: write each ledger
        for _, ledger_rel, header, rows_after, new_ids, _, _ in ledger_changes:
            if not new_ids:
                continue
            ledger_path = package_root / ledger_rel
            backup_path = _backup_file(ledger_path)
            try:
                rel_backup = str(backup_path.relative_to(package_root)).replace("\\", "/")
            except Exception:
                rel_backup = str(backup_path).replace("\\", "/")
            print(f"[~] backup: {ledger_rel} -> {rel_backup}")
            _write_ledger_csv(ledger_path, header=header, rows=rows_after)
            preview_limit = 30
            preview = new_ids[:preview_limit]
            suffix = "" if len(new_ids) <= preview_limit else f", ...(+{len(new_ids) - preview_limit})"
            print(f"[+] updated: {ledger_rel}（+{len(new_ids)}）")
            print(f"    new task_node_id: {', '.join(preview)}{suffix}")

        _run_harden(scripts_dir=scripts_dir, project_root=project_root, package_root=package_root)
        print("[~] refreshed: harden_package.py")
        return 0

    smart_split_raw = (args.smart_split_tree or "").strip()
    if smart_split_raw:
        if args.select.strip() or expand_tree_raw:
            raise SystemExit("不允许将 `--smart-split-tree` 与 `--select/--expand-tree` 同时使用。")
        plan_topology = effective_plan_topology(meta)
        if plan_topology != "TREE":
            raise SystemExit(f"仅 `@plan_topology=TREE` 支持 --smart-split-tree，当前：{plan_topology}")

        recommend_mode = (args.recommend or "heuristic").strip().lower()
        if recommend_mode not in SMART_SPLIT_RECOMMEND_MODES:
            allowed = ",".join(sorted(SMART_SPLIT_RECOMMEND_MODES))
            raise SystemExit(f"未知 --recommend：{args.recommend}（仅支持 {allowed}）")

        split_profile = (args.split_profile or "tight").strip().lower()
        if split_profile not in SMART_SPLIT_PROFILES:
            allowed = ",".join(SMART_SPLIT_PROFILES)
            raise SystemExit(f"未知 --split-profile：{args.split_profile}（仅支持 {allowed}）")

        effective_max_children = (
            int(args.max_children)
            if args.max_children is not None
            else SMART_SPLIT_PROFILE_DEFAULT_MAX_CHILDREN[split_profile]
        )
        if effective_max_children < 2 or effective_max_children > 20:
            raise SystemExit("`--max-children` 仅支持 2-20。")
        if args.max_children is not None:
            recommended_min, recommended_max = SMART_SPLIT_PROFILE_RECOMMENDED_RANGE[split_profile]
            if effective_max_children < recommended_min or effective_max_children > recommended_max:
                print(
                    "[!] warning: --max-children 超出 --split-profile 推荐区间，已按显式输入继续执行："
                    f" profile={split_profile} recommend={recommended_min}-{recommended_max}"
                    f" max_children={effective_max_children}"
                )

        parent_task_node_id = smart_split_raw
        ledger_path, header, parent_row = _find_parent_row_for_smart_split(
            package_root=package_root, parent_task_node_id=parent_task_node_id
        )
        ledger_rel = str(ledger_path.relative_to(package_root)).replace("\\", "/")

        template_rows = _build_smart_split_template_rows(
            package_root=package_root,
            parent_task_node_id=parent_task_node_id,
            parent_row=parent_row,
            recommend_mode=recommend_mode,
            max_children=effective_max_children,
        )

        new_ids, rows_after, audit_lines = _plan_expand_tree_for_ledger(
            ledger_path=ledger_path,
            template_rows=template_rows,
            apply=args.apply,
        )

        print(f"方案包：{package_root.as_posix()}")
        print("- @plan_topology: TREE")
        print(f"- --smart-split-tree: {parent_task_node_id}")
        print(f"- --recommend: {recommend_mode}")
        print(f"- --split-profile: {split_profile}")
        print(f"- --max-children: {effective_max_children}")
        print(f"- target ledger: {ledger_rel}")
        print("")

        if not new_ids:
            print("（无变更）目标父节点已存在同级子任务，或没有可新增子节点。")
            return 0

        print("计划变更摘要（dry-run 预览）")
        print(f"- ledger: `{ledger_rel}`")
        print(f"  - 新增行数：{len(new_ids)}")
        print(f"  - 新增 task_node_id：{', '.join(new_ids)}")
        for line in audit_lines:
            print(f"  {line}")
        print("")

        preview_rows = {ledger_rel: rows_after}
        _print_depends_on_redundancy_hints(
            package_root=package_root,
            enabled_modules=enabled_modules,
            preview_rows_by_ledger_rel=preview_rows,
        )
        if not args.apply:
            print("如需写入，请追加 `--apply`（建议在自动化环境加 `--yes`）。")
            return 0

        _confirm_apply(yes=bool(args.yes), prompt="确认写入到 ledger.csv 并刷新 harden？输入 yes 继续：")
        backup_path = _backup_file(ledger_path)
        try:
            rel_backup = str(backup_path.relative_to(package_root)).replace("\\", "/")
        except Exception:
            rel_backup = str(backup_path).replace("\\", "/")
        print(f"[~] backup: {ledger_rel} -> {rel_backup}")
        _write_ledger_csv(ledger_path, header=header, rows=rows_after)
        preview_limit = 30
        preview = new_ids[:preview_limit]
        suffix = "" if len(new_ids) <= preview_limit else f", ...(+{len(new_ids) - preview_limit})"
        print(f"[+] updated: {ledger_rel}（+{len(new_ids)}）")
        print(f"    new task_node_id: {', '.join(preview)}{suffix}")

        scripts_dir = Path(__file__).resolve().parent
        _run_harden(scripts_dir=scripts_dir, project_root=project_root, package_root=package_root)
        print("[~] refreshed: harden_package.py")
        return 0

    ssot_flags = _ssot_stage_flags(package_root)
    ssot_done = sum(1 for k in ("A", "B", "C", "D") if ssot_flags.get(k))

    ui_module_preferred = "ui/prototype" if prototype_mode == "SEPARATE" else "ui/frontend-prototype"
    ui_candidates = [ui_module_preferred, "ui/prototype", "ui/frontend-prototype"]
    ui_enabled_module = next((m for m in ui_candidates if m in enabled_modules), "")
    ui_enabled = bool(ui_enabled_module)
    ui_done = _ledger_complete(package_root / _module_ledger_path(ui_enabled_module)) if ui_enabled_module else False

    frontend_enabled = "frontend/static" in enabled_modules
    backend_enabled = "backend/implementation" in enabled_modules
    frontend_done = _ledger_complete(package_root / _module_ledger_path("frontend/static")) if frontend_enabled else False
    backend_done = (
        _ledger_complete(package_root / _module_ledger_path("backend/implementation")) if backend_enabled else False
    )

    test_frontend_module = "test/frontend-acceptance"
    test_backend_module = "test/backend-acceptance"
    test_frontend_enabled = test_frontend_module in enabled_modules
    test_backend_enabled = test_backend_module in enabled_modules
    test_frontend_done = (
        test_frontend_enabled and _ledger_complete(package_root / _module_ledger_path(test_frontend_module))
    )
    test_backend_done = (
        test_backend_enabled and _ledger_complete(package_root / _module_ledger_path(test_backend_module))
    )

    stage2_done = False
    if delivery_intent == "FULLSTACK":
        stage2_done = frontend_enabled and backend_enabled and frontend_done and backend_done
    elif delivery_intent == "FRONTEND_ONLY":
        stage2_done = frontend_enabled and frontend_done
    elif delivery_intent == "BACKEND_ONLY":
        stage2_done = backend_enabled and backend_done

    integration_enabled = "integration/fe-be" in enabled_modules
    if delivery_intent != "FULLSTACK":
        integration_done = True
    else:
        integration_done = integration_enabled and _ledger_complete(package_root / _module_ledger_path("integration/fe-be"))

    test_enabled = expected_test in enabled_modules
    test_done = test_enabled and _ledger_complete(package_root / _module_ledger_path(expected_test))

    if delivery_intent == "FULLSTACK":
        stage3_done = integration_done and test_done
    else:
        stage3_done = test_done

    final_review_module = "meta/final-review"
    final_review_enabled = final_review_module in enabled_modules
    final_review_done = (
        _ledger_complete(package_root / _module_ledger_path(final_review_module)) if final_review_enabled else False
    )

    selections = {s.strip().lower() for s in (args.select or "").split(",") if s.strip()}
    if "final_review" in selections:
        args.show_stage4 = True

    suppress_initial = bool(args.apply and selections)
    if not suppress_initial:
        print(f"方案包：{package_root.as_posix()}")
        print(f"- @phase: {phase}")
        print(f"- @delivery_intent: {delivery_intent}")
        print(f"- @prototype_mode: {prototype_mode}")
        print(f"- SSOT 完成度: {ssot_done}/4")
        print(f"- @requirement_score: {requirement_score_raw or '[?]'}（门禁：进入阶段 E+ 需 >=9）")
        print("")

        print("用户视图阶段（1-4）")
        for code, done, title in _stage_view(
            ssot_done=ssot_done,
            score_ok=score_ok,
            stage2_done=stage2_done,
            stage3_done=stage3_done,
            final_review_enabled=(final_review_enabled or args.show_stage4),
            final_review_done=final_review_done,
        ):
            print(f"- [{_format_checkbox(done)}] {code}：{title}")
        print("")

    if not selections:
        print("可选动作（按当前阶段）")
        if ssot_done < 4:
            print("- 先补齐 SSOT 引用链（requirement-source -> prd -> schema-baseline -> interaction-model）")
            print("- （可选）如需先生成 data SSOT 草稿（仍需你确认）：")
            print(f'- 建议运行：python "<path-to-skill>/scripts/draft_ssot.py" {package_root.name} --path "<project-root>"')
            print(f'- 建议运行：python "<path-to-skill>/scripts/validate_package.py" {package_root.name} --path "<project-root>"')
            return 0
        if not score_ok:
            print("- 先在 manifest.md 填写 @requirement_score>=9（或用 advance_phase --score 写入）")
            print(
                f'- 下一步示例：python "<path-to-skill>/scripts/advance_phase.py" {package_root.name} --path "<project-root>" --to E --score 9'
            )
            return 0

        impl_rows: List[Tuple[str, str, bool, bool]] = []
        if prototype_mode != "SKIP":
            impl_rows.append(("ui", _module_title_zh("ui", prototype_mode=prototype_mode), ui_enabled, ui_done))
        if delivery_intent in {"FULLSTACK", "FRONTEND_ONLY"}:
            impl_rows.append(
                ("frontend", _module_title_zh("frontend/static", prototype_mode=prototype_mode), frontend_enabled, frontend_done)
            )
        if delivery_intent in {"FULLSTACK", "BACKEND_ONLY"}:
            impl_rows.append(
                ("backend", _module_title_zh("backend/implementation", prototype_mode=prototype_mode), backend_enabled, backend_done)
            )

        if not stage2_done:
            print("- 阶段2：选择并执行实现模块（可多选；完成台账后才能进入对接/验收）")
            missing = [k for k, _, enabled, _ in impl_rows if not enabled]
            for key, title, enabled, done in impl_rows:
                box = _format_checkbox(enabled and done)
                suffix = "（未启用）" if not enabled else ("（已启用，未完成）" if not done else "")
                print(f"  - [{box}] {key}: {title}{suffix}")
            if delivery_intent in {"FULLSTACK", "FRONTEND_ONLY"} and frontend_enabled:
                box = _format_checkbox(test_frontend_enabled and test_frontend_done)
                suffix = (
                    "（未启用）"
                    if not test_frontend_enabled
                    else ("（已启用，未完成）" if not test_frontend_done else "")
                )
                title = _module_title_zh(test_frontend_module, prototype_mode=prototype_mode)
                print(f"  - [{box}] test_frontend: {title}{suffix}")
            if delivery_intent in {"FULLSTACK", "BACKEND_ONLY"} and backend_enabled:
                box = _format_checkbox(test_backend_enabled and test_backend_done)
                suffix = (
                    "（未启用）"
                    if not test_backend_enabled
                    else ("（已启用，未完成）" if not test_backend_done else "")
                )
                title = _module_title_zh(test_backend_module, prototype_mode=prototype_mode)
                print(f"  - [{box}] test_backend: {title}{suffix}")
            if delivery_intent == "FULLSTACK" and not (frontend_enabled and backend_enabled):
                print("- 提示：FULLSTACK 若要进入对接/联调，必须同时启用并完成 frontend + backend。")
            if delivery_intent == "FULLSTACK":
                print("- 可选：单端验收可在阶段2提前生成/执行（不依赖联调）；建议完成后再进入对接。")
            if missing:
                print(f"- 下一步：选择要生成的模块：{','.join(missing)}")
                suggest = ",".join(missing)
                print(
                    f'- 选择后执行：python "<path-to-skill>/scripts/continue_package.py" {package_root.name} --path "<project-root>" --select {suggest} --apply'
                )
            else:
                print("- 下一步：推进已启用模块台账到 DONE/SKIPPED。")
                early_suggest: List[str] = []
                if delivery_intent in {"FULLSTACK", "FRONTEND_ONLY"} and frontend_enabled and not test_frontend_enabled:
                    early_suggest.append("test_frontend")
                if delivery_intent in {"FULLSTACK", "BACKEND_ONLY"} and backend_enabled and not test_backend_enabled:
                    early_suggest.append("test_backend")
                if early_suggest:
                    suggest = ",".join(early_suggest)
                    print(
                        f'- （可选）生成单端验收：python "<path-to-skill>/scripts/continue_package.py" {package_root.name} --path "<project-root>" --select {suggest} --apply'
                    )
            return 0

        if delivery_intent == "FULLSTACK":
            if not integration_enabled:
                if (frontend_enabled and not test_frontend_done) or (backend_enabled and not test_backend_done):
                    print("- 提示：可选先完成单端验收（test_frontend/test_backend），再进入对接/联调。")
                print("- 阶段3：可生成前后端对接方案包（integration/fe-be）")
                print(
                    f'- 执行：python "<path-to-skill>/scripts/continue_package.py" {package_root.name} --path "<project-root>" --select integration --apply'
                )
                return 0
            if not integration_done:
                print("- 阶段3：当前处于对接执行阶段：请推进 `integration/fe-be` 台账到 DONE/SKIPPED")
                return 0

        if not test_enabled:
            print(f"- 阶段3：可生成测试验收方案包：`{expected_test}`")
            print(
                f'- 执行：python "<path-to-skill>/scripts/continue_package.py" {package_root.name} --path "<project-root>" --select test --apply'
            )
            return 0
        if not test_done:
            print(f"- 阶段3：当前处于测试验收执行阶段：请推进 `{expected_test}` 台账到 DONE/SKIPPED")
            return 0

        print("- 阶段3 已完成：对接/验收台账已完成。")
        if args.show_stage4:
            print("- 可选：生成阶段4 总验收审查台账（仅在显式要求时使用）")
            print(
                f'- 执行：python "<path-to-skill>/scripts/continue_package.py" {package_root.name} --path "<project-root>" --select final_review --apply'
            )
        return 0

    if not args.apply:
        to_phase = _select_to_phase(selections, current_phase=phase)
        enable_modules: List[str] = []
        if selections & {"ui"}:
            enable_modules.append("ui/prototype" if prototype_mode == "SEPARATE" else "ui/frontend-prototype")
        if selections & {"frontend"}:
            enable_modules.append("frontend/static")
        if selections & {"backend"}:
            enable_modules.append("backend/implementation")
        if selections & {"test_frontend"}:
            enable_modules.append(test_frontend_module)
        if selections & {"test_backend"}:
            enable_modules.append(test_backend_module)
        if selections & {"final_review"}:
            enable_modules.append(final_review_module)
        enable_arg = ",".join(enable_modules)
        score_arg = args.score.strip()
        print("")
        print("（预览）建议命令：")
        parts = [
            f'python "<path-to-skill>/scripts/advance_phase.py" {package_root.name} --path "<project-root>" --to {to_phase}'
        ]
        if score_arg:
            parts.append(f"--score {score_arg}")
        if enable_arg:
            parts.append(f"--enable {enable_arg}")
        print("- " + " ".join(parts))
        print("- 如需执行，加 `--apply`。")
        return 0

    illegal = selections - {"ui", "frontend", "backend", "test_frontend", "test_backend", "integration", "test", "final_review"}
    if illegal:
        raise SystemExit(f"未知选择项：{', '.join(sorted(illegal))}")

    if selections & {"integration"} and selections & ({"test"} | EARLY_TEST_KEYS):
        raise SystemExit("不允许同时选择 integration + test：请先生成并完成对接台账，再进入测试验收阶段。")
    if selections & {"integration"} and selections & {"ui", "frontend", "backend"}:
        raise SystemExit("不允许在同一次选择中混合 implementation 与 integration：请先在阶段2启用实现模块。")
    if selections & ({"test"} | EARLY_TEST_KEYS) and selections & {"ui", "frontend", "backend"}:
        raise SystemExit("不允许在同一次选择中混合 implementation 与 test：请先完成实现并满足门禁，再生成测试验收台账。")

    if selections & {"ui"} and prototype_mode == "SKIP":
        raise SystemExit("`@prototype_mode=SKIP` 不允许选择 ui：请改为 SEPARATE 或 FRONTEND_AS_PROTOTYPE。")

    if selections & {"frontend"} and delivery_intent == "BACKEND_ONLY":
        raise SystemExit("`@delivery_intent=BACKEND_ONLY` 不允许选择 frontend。")
    if selections & {"backend"} and delivery_intent == "FRONTEND_ONLY":
        raise SystemExit("`@delivery_intent=FRONTEND_ONLY` 不允许选择 backend。")
    if selections & {"test_frontend"} and delivery_intent == "BACKEND_ONLY":
        raise SystemExit("`@delivery_intent=BACKEND_ONLY` 不允许选择 test_frontend。")
    if selections & {"test_backend"} and delivery_intent == "FRONTEND_ONLY":
        raise SystemExit("`@delivery_intent=FRONTEND_ONLY` 不允许选择 test_backend。")

    if selections & {"integration"} and delivery_intent != "FULLSTACK":
        raise SystemExit("仅 `@delivery_intent=FULLSTACK` 允许选择 integration。")
    if selections & {"integration"} and not stage2_done:
        raise SystemExit("阶段门禁未通过：生成 integration 前，需要先完成 frontend + backend 的实现台账。")
    if selections & {"test_frontend"} and not frontend_enabled:
        raise SystemExit("阶段门禁未通过：生成 test_frontend 前，需要先启用 `frontend/static`。")
    if selections & {"test_backend"} and not backend_enabled:
        raise SystemExit("阶段门禁未通过：生成 test_backend 前，需要先启用 `backend/implementation`。")
    if selections & {"test"} and delivery_intent == "FULLSTACK" and not integration_done:
        raise SystemExit("阶段门禁未通过：生成 test 前，需要先完成 `integration/fe-be` 台账。")
    if selections & {"test"} and delivery_intent != "FULLSTACK" and not stage2_done:
        raise SystemExit("阶段门禁未通过：生成 test 前，需要先完成实现台账。")
    if selections & {"final_review"} and not stage3_done:
        raise SystemExit("阶段门禁未通过：阶段4（总验收审查）仅建议在阶段3（对接/验收）完成后生成。")

    score_arg = args.score.strip()
    to_phase = _select_to_phase(selections, current_phase=phase)
    if to_phase in {"E", "F", "G", "H"} and not score_ok and not score_arg:
        raise SystemExit("阶段门禁未通过：进入阶段 E+ 需要 @requirement_score>=9（请传 --score 9 或先在 manifest.md 填写）")
    if to_phase in {"E", "F"} and ssot_done < 4:
        raise SystemExit("SSOT 门禁未通过：请先补齐 SSOT 引用链并通过 validate_package.py。")

    enable_modules: List[str] = []
    if selections & {"ui"}:
        enable_modules.append("ui/prototype" if prototype_mode == "SEPARATE" else "ui/frontend-prototype")
    if selections & {"frontend"}:
        enable_modules.append("frontend/static")
    if selections & {"backend"}:
        enable_modules.append("backend/implementation")
    if selections & {"test_frontend"}:
        enable_modules.append(test_frontend_module)
    if selections & {"test_backend"}:
        enable_modules.append(test_backend_module)
    if selections & {"final_review"}:
        enable_modules.append(final_review_module)
    enable_arg = ",".join(enable_modules)
    scripts_dir = Path(__file__).resolve().parent
    _run_advance_phase(
        scripts_dir,
        project_root=project_root,
        package_root=package_root,
        to_phase=to_phase,
        score=score_arg,
        enable=enable_arg,
    )
    refresh_cmd = [
        sys.executable,
        str(Path(__file__).resolve()),
        str(package_root).replace("\\", "/"),
        "--path",
        str(project_root).replace("\\", "/"),
    ]
    if args.show_stage4:
        refresh_cmd.append("--show-stage4")
    subprocess.run(refresh_cmd, cwd=str(scripts_dir), check=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
