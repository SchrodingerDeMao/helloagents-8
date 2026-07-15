#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Sequence, Set, Tuple

sys.dont_write_bytecode = True

from plan_tree_tokens import parse_trace_id
from validate_package import HA_REQ_LIST_BEGIN, HA_REQ_LIST_END, REQ_LIST_LINE_RE
from utils import (
    configure_utf8_io,
    enabled_modules_from_manifest_meta,
    effective_integration_profile,
    effective_package_size_mode,
    effective_plan_topology,
    load_template,
    normalize_phase,
    parse_manifest_meta,
    parse_requirement_score,
    read_text,
    render_template,
    resolve_package_path,
    skill_bindings_placeholders,
    utc_now_iso,
    write_text,
)


AUTO_BEGIN = "<!-- HA_AUTO:BEGIN package-harden:v1 -->"
AUTO_END = "<!-- HA_AUTO:END package-harden:v1 -->"

TASK_SLICE_AUTO_BEGIN = "<!-- HA_AUTO:BEGIN task-slice-ledger:v1 -->"
TASK_SLICE_AUTO_END = "<!-- HA_AUTO:END task-slice-ledger:v1 -->"

SKILL_BINDINGS_AUTO_BEGIN_RE = re.compile(
    r"^<!--\s*HA_AUTO:BEGIN\s+skill-bindings:(?P<key>SKILL_BINDINGS_[A-Z_]+):v1\s*-->$"
)
SKILL_BINDINGS_AUTO_END_RE = re.compile(
    r"^<!--\s*HA_AUTO:END\s+skill-bindings:(?P<key>SKILL_BINDINGS_[A-Z_]+):v1\s*-->$"
)


MODULE_ORDER: List[str] = [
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
]


def _template_dir() -> Path:
    return Path(__file__).resolve().parent.parent / "helloagents-templates"


def _render_from_template(template_name: str, replacements: Dict[str, str]) -> str:
    content = load_template(_template_dir(), template_name)
    return render_template(content, replacements)


def _parse_feature(manifest_text: str, package_root: Path) -> str:
    m = re.search(r"^#\s*HelloAgents v9 方案包：\s*(.+?)\s*$", manifest_text or "", re.MULTILINE)
    if m:
        return m.group(1).strip()
    # fallback: `YYYYMMDDHHMM_<slug>`
    name = package_root.name
    if "_" in name:
        return name.split("_", 1)[1].replace("-", " ").strip()
    return name


def _files_to_templates_for_modules(enabled_modules: Set[str], *, integration_profile: str) -> Dict[str, str]:
    # 注意：模板选择必须可追溯且不静默回退。对接模块按 integration_profile 分级选择。
    files: Dict[str, str] = {
        "tracks/product/requirement-source.md": "tracks-product-requirement-source-template.md",
        "tracks/product/prd.md": "tracks-product-prd-template.md",
        "tracks/product/business-flow.mmd": "tracks-product-business-flow-template.mmd",
        "tracks/ux/interaction-flow.mmd": "tracks-ux-interaction-flow-template.mmd",
        "tracks/data/schema-baseline.md": "tracks-data-schema-baseline-template.md",
        "tracks/data/schema-migration.sql": "tracks-data-schema-migration-template.sql",
        "tracks/data/interaction-model.md": "tracks-data-interaction-model-template.md",
        "tracks/acceptance/release-gate.md": "tracks-acceptance-release-gate-template.md",
        "outputs/why.md": "outputs-why-template.md",
        "outputs/how.md": "outputs-how-template.md",
        # outputs/task.md 与 ledgers/index.md 由 harden 生成（不在此处用模板覆盖）
        "ledgers/data/schema-baseline/ledger.csv": "ledger-data-schema-baseline-template.csv",
        "ledgers/data/interaction-model/ledger.csv": "ledger-data-interaction-model-template.csv",
        "outputs/tasks/data/schema-baseline-task.md": "tasks-data-schema-baseline-template.md",
        "outputs/tasks/data/interaction-model-task.md": "tasks-data-interaction-model-template.md",
    }

    if "backend/implementation" in enabled_modules:
        files["tracks/backend/api-spec.md"] = "tracks-backend-api-spec-template.md"
        files["ledgers/backend/implementation/ledger.csv"] = "ledger-backend-implementation-template.csv"
        files["outputs/tasks/backend/implementation-task.md"] = "tasks-backend-implementation-template.md"

    if "frontend/static" in enabled_modules:
        files["tracks/frontend/implementation-and-interaction.md"] = (
            "tracks-frontend-implementation-and-interaction-template.md"
        )
        files["ledgers/frontend/static/ledger.csv"] = "ledger-frontend-static-template.csv"
        files["outputs/tasks/frontend/static-task.md"] = "tasks-frontend-static-template.md"

    if "ui/prototype" in enabled_modules:
        files["tracks/ui/prototype-spec.md"] = "tracks-ui-prototype-spec-template.md"
        files["tracks/ui/prototype-delivery.md"] = "tracks-ui-prototype-delivery-template.md"
        files["ledgers/ui/prototype/ledger.csv"] = "ledger-ui-prototype-template.csv"
        files["outputs/tasks/ui/prototype-task.md"] = "tasks-ui-prototype-template.md"

    if "ui/frontend-prototype" in enabled_modules:
        files["tracks/ui/prototype-spec.md"] = "tracks-ui-prototype-spec-template.md"
        files["tracks/ui/prototype-delivery.md"] = "tracks-ui-prototype-delivery-template.md"
        files["ledgers/ui/frontend-prototype/ledger.csv"] = "ledger-ui-frontend-prototype-template.csv"
        files["outputs/tasks/ui/frontend-prototype-task.md"] = "tasks-ui-frontend-prototype-template.md"

    is_fullstack_fe_be = {"frontend/static", "backend/implementation"}.issubset(enabled_modules)

    if "integration/contract-freeze" in enabled_modules:
        files["ledgers/integration/contract-freeze/ledger.csv"] = "ledger-integration-contract-freeze-template.csv"
        files["outputs/tasks/integration/contract-freeze-task.md"] = "tasks-integration-contract-freeze-template.md"

    # FULLSTACK：实现前需要冻结契约载体（默认生成，不依赖启用 integration/fe-be）
    if is_fullstack_fe_be:
        if integration_profile == "MINIMAL_REQUIRED":
            files["tracks/integration/fe-be-contract.md"] = "tracks-integration-fe-be-contract-minimal-template.md"
            files["outputs/integration/fe-be-handoff.md"] = "outputs-integration-fe-be-handoff-minimal-template.md"
        else:
            files["tracks/integration/fe-be-contract.md"] = "tracks-integration-fe-be-contract-template.md"
            files["outputs/integration/fe-be-handoff.md"] = "outputs-integration-fe-be-handoff-template.md"

    if "integration/fe-be" in enabled_modules:
        # 默认兼容：未声明或非法值会在 meta 归一化阶段被处理/阻断。
        if integration_profile == "MINIMAL_REQUIRED":
            files["tracks/integration/fe-be-contract.md"] = "tracks-integration-fe-be-contract-minimal-template.md"
            files["outputs/integration/fe-be-handoff.md"] = "outputs-integration-fe-be-handoff-minimal-template.md"
            files["ledgers/integration/fe-be/ledger.csv"] = "ledger-integration-fe-be-minimal-template.csv"
            files["outputs/tasks/integration/fe-be-task.md"] = "tasks-integration-fe-be-minimal-template.md"
        else:
            files["tracks/integration/fe-be-contract.md"] = "tracks-integration-fe-be-contract-template.md"
            files["outputs/integration/fe-be-handoff.md"] = "outputs-integration-fe-be-handoff-template.md"
            files["ledgers/integration/fe-be/ledger.csv"] = "ledger-integration-fe-be-template.csv"
            files["outputs/tasks/integration/fe-be-task.md"] = "tasks-integration-fe-be-template.md"

    if "test/frontend-acceptance" in enabled_modules:
        files["tracks/test/test-cases.md"] = "tracks-test-test-cases-template.md"
        files["tracks/test/test-procedure.md"] = "tracks-test-test-procedure-template.md"
        files["ledgers/test/frontend-acceptance/ledger.csv"] = "ledger-test-frontend-acceptance-template.csv"
        files["outputs/tasks/test/frontend-acceptance-task.md"] = "tasks-test-frontend-acceptance-template.md"

    if "test/backend-acceptance" in enabled_modules:
        files["tracks/test/test-cases.md"] = "tracks-test-test-cases-template.md"
        files["tracks/test/test-procedure.md"] = "tracks-test-test-procedure-template.md"
        files["ledgers/test/backend-acceptance/ledger.csv"] = "ledger-test-backend-acceptance-template.csv"
        files["outputs/tasks/test/backend-acceptance-task.md"] = "tasks-test-backend-acceptance-template.md"

    if "test/integration-acceptance" in enabled_modules:
        files["tracks/test/test-cases.md"] = "tracks-test-test-cases-template.md"
        files["tracks/test/test-procedure.md"] = "tracks-test-test-procedure-template.md"
        files["ledgers/test/integration-acceptance/ledger.csv"] = "ledger-test-integration-acceptance-template.csv"
        files["outputs/tasks/test/integration-acceptance-task.md"] = "tasks-test-integration-acceptance-template.md"

    if "meta/final-review" in enabled_modules:
        files["ledgers/meta/final-review/ledger.csv"] = "ledger-meta-final-review-template.csv"
        files["outputs/tasks/meta/final-review-task.md"] = "tasks-meta-final-review-template.md"

    return files


def _upsert_auto_block(md: str, auto_body_lines: Sequence[str]) -> Tuple[str, bool]:
    lines = (md or "").splitlines()
    auto_block = [AUTO_BEGIN, *list(auto_body_lines), AUTO_END]

    if AUTO_BEGIN in lines and AUTO_END in lines:
        b = lines.index(AUTO_BEGIN)
        e = lines.index(AUTO_END, b + 1)
        new_lines = lines[:b] + auto_block + lines[e + 1 :]
        changed = new_lines != lines
        return "\n".join(new_lines).rstrip() + "\n", changed

    insert_at = 0
    for i, line in enumerate(lines):
        if line.startswith("#"):
            insert_at = i + 1
            break

    prefix = lines[:insert_at]
    suffix = lines[insert_at:]
    new_lines = prefix + ["", *auto_block, ""] + suffix
    changed = new_lines != lines
    return "\n".join(new_lines).rstrip() + "\n", changed


def _upsert_marked_block(
    md: str, begin: str, end: str, body_lines: Sequence[str], insert_after_prefix: str
) -> Tuple[str, bool]:
    lines = (md or "").splitlines()
    block = [begin, *list(body_lines), end]

    if begin in lines and end in lines:
        b = lines.index(begin)
        e = lines.index(end, b + 1)
        new_lines = lines[:b] + block + lines[e + 1 :]
        changed = new_lines != lines
        return "\n".join(new_lines).rstrip() + "\n", changed

    insert_at = 0
    for i, line in enumerate(lines):
        if line.strip().startswith(insert_after_prefix):
            insert_at = i + 1
            break
    else:
        for i, line in enumerate(lines):
            if line.startswith("#"):
                insert_at = i + 1
                break

    prefix = lines[:insert_at]
    suffix = lines[insert_at:]
    new_lines = prefix + ["", *block, ""] + suffix
    changed = new_lines != lines
    return "\n".join(new_lines).rstrip() + "\n", changed


def _refresh_skill_bindings_blocks(md: str, replacements: Dict[str, str]) -> Tuple[str, bool]:
    lines = (md or "").splitlines()
    out: List[str] = []
    changed = False

    i = 0
    while i < len(lines):
        line = lines[i]
        m = SKILL_BINDINGS_AUTO_BEGIN_RE.match(line.strip())
        if not m:
            out.append(line)
            i += 1
            continue

        key = m.group("key")
        out.append(line)
        i += 1

        old_block: List[str] = []
        while i < len(lines):
            end = SKILL_BINDINGS_AUTO_END_RE.match(lines[i].strip())
            if end and end.group("key") == key:
                break
            old_block.append(lines[i])
            i += 1

        new_block = (replacements.get(key) or "- （无特定技能绑定）").splitlines()
        out.extend(new_block)
        if old_block != new_block:
            changed = True

        if i >= len(lines):
            raise SystemExit(f"skill-bindings block 缺少 END 标记：{key}")
        out.append(lines[i])
        i += 1

    return "\n".join(out).rstrip() + "\n", changed


def _sync_skill_bindings_in_package(package_root: Path, replacements: Dict[str, str]) -> List[str]:
    updated: List[str] = []
    for path in sorted(package_root.rglob("*.md"), key=lambda p: str(p)):
        before = read_text(path)
        after, changed = _refresh_skill_bindings_blocks(before, replacements)
        if not changed:
            continue
        write_text(path, after, overwrite=True)
        try:
            updated.append(str(path.relative_to(package_root)).replace("\\", "/"))
        except Exception:
            updated.append(str(path).replace("\\", "/"))
    return updated


def _read_ledger_summary(ledger_path: Path) -> Dict[str, object]:
    summary: Dict[str, object] = {
        "ledger_id": "",
        "lane": "",
        "write_scope": "",
        "total": 0,
        "counts": {},
    }
    if not ledger_path.exists():
        return summary

    with ledger_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        rows = list(reader)
        if not rows:
            return summary

    ledger_id = (rows[0].get("ledger_id") or "").strip()
    lane = (rows[0].get("lane") or "").strip()
    write_scope = ""
    counts: Dict[str, int] = {}
    for row in rows:
        state = (row.get("state") or "").strip() or "[?]"
        counts[state] = counts.get(state, 0) + 1
        ws = (row.get("write_scope") or "").strip()
        if ws and not write_scope:
            write_scope = ws

    summary["ledger_id"] = ledger_id
    summary["lane"] = lane
    summary["write_scope"] = write_scope
    summary["total"] = len(rows)
    summary["counts"] = counts
    return summary


def _read_ledger_rows(ledger_path: Path) -> List[Dict[str, str]]:
    if not ledger_path.exists():
        return []
    with ledger_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        return [dict(r) for r in reader]


def _first_non_empty(rows: Sequence[Dict[str, str]], key: str) -> str:
    for row in rows:
        value = (row.get(key) or "").strip()
        if value:
            return value
    return ""


DEPENDS_ON_PLACEHOLDERS = {"", "[?]", "TBD", "NONE"}
DEPENDS_ON_SPLIT_RE = re.compile(r"[|,]")

WRITE_SCOPE_PLACEHOLDERS = {"", "[?]", "TBD"}
WRITE_SCOPE_SPLIT_RE = re.compile(r"\|")


def _depends_on_token_set(value: str) -> Set[str]:
    raw = (value or "").strip()
    if not raw or raw.upper() in DEPENDS_ON_PLACEHOLDERS:
        return set()
    tokens: Set[str] = set()
    for part in DEPENDS_ON_SPLIT_RE.split(raw):
        token = (part or "").strip()
        if not token or token.upper() in DEPENDS_ON_PLACEHOLDERS:
            continue
        tokens.add(token)
    return tokens


def _collect_dep_union_and_samples(rows: Sequence[Dict[str, str]]) -> Tuple[Set[str], int, List[str]]:
    deps_union: Set[str] = set()
    seen_keys: Set[Tuple[str, ...]] = set()
    samples: List[str] = []

    for row in rows:
        raw_deps = (row.get("depends_on_ledgers") or "").strip()
        dep_set = _depends_on_token_set(raw_deps)
        deps_union |= dep_set

        key = tuple(sorted(dep_set))
        if key in seen_keys:
            continue
        seen_keys.add(key)
        if len(samples) >= 2:
            continue
        task_id = (row.get("task_id") or "[?]").strip() or "[?]"
        task_node_id = (row.get("task_node_id") or "[?]").strip() or "[?]"
        samples.append(f"task_id={task_id} task_node_id={task_node_id} depends_on_ledgers={raw_deps or '[?]'}")

    return deps_union, len(seen_keys), samples


def _split_write_scope_items(value: str) -> List[str]:
    v = (value or "").strip()
    if not v or v in WRITE_SCOPE_PLACEHOLDERS:
        return []
    return [p.strip() for p in WRITE_SCOPE_SPLIT_RE.split(v) if p.strip()]


def _scope_overlap(a: str, b: str) -> bool:
    if a == b:
        return True
    a_is_dir = a.endswith("/")
    b_is_dir = b.endswith("/")
    if not a_is_dir and not b_is_dir:
        return False
    if a_is_dir and b_is_dir:
        return a.startswith(b) or b.startswith(a)
    if a_is_dir:
        return b.startswith(a)
    return a.startswith(b)


def _first_scope_overlap(a_items: Sequence[str], b_items: Sequence[str]) -> Tuple[str, str] | None:
    for a in a_items:
        for b in b_items:
            if _scope_overlap(a, b):
                return a, b
    return None


def _group_non_conflicting(nodes: List[str], conflicts: Dict[str, Set[str]]) -> List[List[str]]:
    groups: List[List[str]] = []
    for node in nodes:
        placed = False
        for group in groups:
            if all(other not in conflicts.get(node, set()) for other in group):
                group.append(node)
                placed = True
                break
        if not placed:
            groups.append([node])
    return groups


def _cycle_nodes_in_graph(deps: Dict[str, Set[str]]) -> Set[str]:
    visited: Set[str] = set()
    stack: Set[str] = set()
    cycle: Set[str] = set()

    def dfs(node: str) -> None:
        if node in visited:
            return
        visited.add(node)
        stack.add(node)
        for dep in deps.get(node, set()):
            if dep not in deps:
                continue
            if dep in stack:
                cycle.update(stack)
                continue
            dfs(dep)
        stack.remove(node)

    for node in deps.keys():
        if node not in visited:
            dfs(node)
    return cycle


def _ledger_id_from_ledger_rel(ledger_rel: str) -> str:
    rel = str(ledger_rel or "").strip().replace("\\", "/").strip("/")
    if rel.startswith("ledgers/"):
        rel = rel.removeprefix("ledgers/")
    if rel.endswith("/ledger.csv"):
        rel = rel.removesuffix("/ledger.csv")
    return rel.strip("/")


def _task_context_pack_rel_path(*, ledger_id: str, task_node_id: str) -> str:
    lid = str(ledger_id or "").strip().replace("\\", "/").strip("/")
    nid = str(task_node_id or "").strip()
    return f"outputs/task-context/{lid}/{nid}.json".strip("/")


def _generate_task_slice_ledger_block(
    ledger_rel: str,
    rows: Sequence[Dict[str, str]],
    *,
    plan_topology: str,
) -> List[str]:
    ledger_id = _first_non_empty(rows, "ledger_id") or "[?]"
    lane = _first_non_empty(rows, "lane") or "[?]"
    depends_on_ledgers = _first_non_empty(rows, "depends_on_ledgers") or "[?]"
    upstream_freeze_refs = _first_non_empty(rows, "upstream_freeze_refs") or "[?]"
    write_scope = _first_non_empty(rows, "write_scope") or "[?]"

    lines: List[str] = []
    lines.append("> 自动生成区块：由 `scripts/harden_package.py` 刷新；任务与状态以对应 `ledger.csv` 为准。")
    lines.append(f"> generated_at: {utc_now_iso()}")
    lines.append("")
    lines.append(f"> ledger: `{ledger_rel}`")
    lines.append(f"> ledger_id: `{ledger_id}`")
    lines.append(f"> lane: `{lane}`")
    lines.append(f"> depends_on_ledgers: `{depends_on_ledgers}`")
    lines.append(f"> upstream_freeze_refs: `{upstream_freeze_refs}`")
    lines.append(f"> write_scope: `{write_scope}`")
    lines.append("")
    lines.append("### Ledger 任务（自动）")
    if not rows:
        lines.append("- [ ] `[?]` `[?]`：台账为空或缺少表头")
        return lines

    effective_topology = (plan_topology or "FLAT").strip().upper() or "FLAT"
    if effective_topology == "TREE":
        tree = _build_task_tree(list(rows), topology="TREE")
        lid = _ledger_id_from_ledger_rel(ledger_rel) or ledger_id

        def fmt_summary(node: Dict[str, object]) -> str:
            state = str(node.get("state") or "[?]").strip().upper() or "[?]"
            checked = "x" if state in {"DONE", "SKIPPED"} else " "
            task_id = str(node.get("task_id") or "[?]").strip() or "[?]"
            task_node_id = str(node.get("task_node_id") or "[?]").strip() or "[?]"
            notes = str(node.get("notes") or "").strip() or "[?]"
            trace_id = str(node.get("traceId") or "[?]").strip() or "[?]"
            evidence_id = str(node.get("evidence_id") or "[?]").strip() or "[?]"
            ctx = _task_context_pack_rel_path(ledger_id=lid, task_node_id=task_node_id)
            return (
                f"[{checked}] <code>{_escape_html(task_id)}</code> "
                f"<code>{_escape_html(task_node_id)}</code>：{_escape_html(notes)}"
                f"（state=<code>{_escape_html(state)}</code>, traceId=<code>{_escape_html(trace_id)}</code>, "
                f"evidence=<code>{_escape_html(evidence_id)}</code>） · ctx=<code>{_escape_html(ctx)}</code>"
            )

        def render_node(node: Dict[str, object], indent: str) -> List[str]:
            children = list(node.get("children") or [])
            if not children:
                return [f"{indent}<li>{fmt_summary(node)}</li>"]
            parts: List[str] = []
            parts.append(f"{indent}<li>")
            parts.append(f"{indent}  <details>")
            parts.append(f"{indent}    <summary>{fmt_summary(node)}</summary>")
            parts.append(f"{indent}    <ul>")
            for child in children:
                parts.extend(render_node(child, indent + "      "))
            parts.append(f"{indent}    </ul>")
            parts.append(f"{indent}  </details>")
            parts.append(f"{indent}</li>")
            return parts

        lines.append("<ul>")
        for root in tree:
            lines.extend(render_node(root, "  "))
        lines.append("</ul>")
        return lines

    lid = _ledger_id_from_ledger_rel(ledger_rel) or ledger_id
    for row in rows:
        task_id = (row.get("task_id") or "[?]").strip() or "[?]"
        task_node_id = (row.get("task_node_id") or "[?]").strip() or "[?]"
        trace_id = (row.get("traceId") or "[?]").strip() or "[?]"
        evidence_id = (row.get("evidence_id") or "[?]").strip() or "[?]"
        state = (row.get("state") or "[?]").strip() or "[?]"
        notes = (row.get("notes") or "").strip() or "[?]"
        ctx = _task_context_pack_rel_path(ledger_id=lid, task_node_id=task_node_id)
        checked = "x" if state in {"DONE", "SKIPPED"} else " "
        lines.append(
            f"- [{checked}] `{task_id}` `{task_node_id}`：{notes}（state=`{state}`, traceId=`{trace_id}`, evidence=`{evidence_id}`） · ctx=`{ctx}`"
        )
    return lines


def _sync_task_slices_from_ledgers(
    package_root: Path,
    enabled_modules: Set[str],
    *,
    plan_topology: str,
) -> List[str]:
    updated: List[str] = []
    for module in _enabled_modules_in_order(enabled_modules):
        ledger_rel = _module_ledger_path(module)
        task_rel = _module_task_slice_path(module)
        ledger_path = package_root / ledger_rel
        task_path = package_root / task_rel
        rows = _read_ledger_rows(ledger_path)
        block = _generate_task_slice_ledger_block(ledger_rel, rows, plan_topology=plan_topology)

        before = read_text(task_path) if task_path.exists() else f"# Task Slice（{module}）\n\n## 任务清单\n"
        after, changed = _upsert_marked_block(
            before, TASK_SLICE_AUTO_BEGIN, TASK_SLICE_AUTO_END, block, insert_after_prefix="## 任务清单"
        )
        if not changed:
            continue
        write_text(task_path, after, overwrite=True)
        updated.append(task_rel)
    return updated


_TASK_MULTI_SPLIT_RE = re.compile(r"[|,]")


def _split_multi_keep_order(raw: str, *, placeholders: Set[str]) -> List[str]:
    blocked = {str(x).strip().upper() for x in (placeholders or set()) if str(x).strip()}
    out: List[str] = []
    seen: Set[str] = set()
    for part in _TASK_MULTI_SPLIT_RE.split((raw or "").strip()):
        token = (part or "").strip()
        if not token:
            continue
        if token.upper() in blocked:
            continue
        if token in seen:
            continue
        seen.add(token)
        out.append(token)
    return out


_SSOT_REL_PATHS_FOR_CONTEXT = [
    "tracks/product/requirement-source.md",
    "tracks/product/prd.md",
    "tracks/data/schema-baseline.md",
    "tracks/data/interaction-model.md",
]


def _task_slice_md_for_ledger_id(ledger_id: str) -> str:
    parts = [p for p in str(ledger_id or "").strip().replace("\\", "/").split("/") if p]
    if not parts:
        return ""
    lane = parts[0]
    module = parts[-1]
    return f"outputs/tasks/{lane}/{module}-task.md"


def _merge_freeze_chain_from_rows(rows: Sequence[Dict[str, str]]) -> List[str]:
    out: List[str] = []
    seen: Set[str] = set()
    blocked = {x.upper() for x in FREEZE_REF_PLACEHOLDERS if x}
    for row in rows:
        raw = (row.get("upstream_freeze_refs") or "").strip()
        for token in _split_multi_keep_order(raw, placeholders=FREEZE_REF_PLACEHOLDERS):
            if token.upper() in blocked:
                continue
            if token in seen:
                continue
            seen.add(token)
            out.append(token)
    return out


def _task_context_pack_payload_v1(
    *,
    feature: str,
    generated_at: str,
    package_rel: str,
    plan_topology: str,
    integration_profile: str,
    prototype_mode: str,
    package_size_mode: str,
    ledger_id: str,
    lane: str,
    task_row: Dict[str, str],
    ancestors: List[Dict[str, str]],
    ssot_paths: List[str],
    depends_on_paths: List[Dict[str, str]],
) -> Dict[str, object]:
    task_node_id = (task_row.get("task_node_id") or "").strip()
    task_id = (task_row.get("task_id") or "").strip()
    breadcrumb_nodes = [a.get("task_node_id") or "" for a in ancestors if (a.get("task_node_id") or "").strip()]
    breadcrumb_nodes.append(task_node_id)
    breadcrumb = " > ".join([n for n in breadcrumb_nodes if n.strip()])

    chain_rows = [*ancestors, task_row]
    upstream_freeze_chain = _merge_freeze_chain_from_rows(chain_rows)
    depends_on_ledgers_raw = (task_row.get("depends_on_ledgers") or "").strip()
    depends_on_ledgers = _split_multi_keep_order(depends_on_ledgers_raw, placeholders=DEPENDS_ON_PLACEHOLDERS)

    ledger_id_rel = str(ledger_id).strip().replace("\\", "/").strip("/")
    ledger_csv = f"ledgers/{ledger_id_rel}/ledger.csv".replace("//", "/").strip("/")
    task_slice_md = _task_slice_md_for_ledger_id(ledger_id)

    return {
        "artifact_type": "ha_task_context_pack",
        "artifact_version": 1,
        "meta": {
            "feature": str(feature or "").strip(),
            "generated_at": str(generated_at or "").strip(),
            "package_rel": str(package_rel or "").strip(),
            "ledger_id": str(ledger_id or "").strip(),
            "lane": str(lane or "").strip(),
            "task_node_id": task_node_id,
            "task_id": task_id,
            "plan_topology": str(plan_topology or "").strip(),
            "integration_profile": str(integration_profile or "").strip(),
            "prototype_mode": str(prototype_mode or "").strip(),
            "package_size_mode": str(package_size_mode or "").strip(),
            "source_priority": "user > SSOT > code/receipts > experience",
        },
        "task": {
            "state": (task_row.get("state") or "").strip(),
            "notes": (task_row.get("notes") or "").strip(),
            "traceId": (task_row.get("traceId") or "").strip(),
            "evidence_id": (task_row.get("evidence_id") or "").strip(),
            "write_scope": (task_row.get("write_scope") or "").strip(),
            "deliverable_refs": (task_row.get("deliverable_refs") or "").strip(),
            "depends_on_ledgers": depends_on_ledgers_raw,
            "upstream_freeze_refs": (task_row.get("upstream_freeze_refs") or "").strip(),
        },
        "chain": {
            "ancestors": [
                {
                    "task_node_id": (a.get("task_node_id") or "").strip(),
                    "task_id": (a.get("task_id") or "").strip(),
                    "state": (a.get("state") or "").strip(),
                    "notes": (a.get("notes") or "").strip(),
                    "traceId": (a.get("traceId") or "").strip(),
                    "evidence_id": (a.get("evidence_id") or "").strip(),
                }
                for a in ancestors
            ],
            "breadcrumb": breadcrumb,
        },
        "refs": {
            "ssot_paths": ssot_paths,
            "self_paths": {
                "ledger_csv": ledger_csv,
                "task_slice_md": task_slice_md,
                "task_md": "outputs/task.md",
                "plan_tree_html": "outputs/plan-tree.html",
            },
            "upstream_freeze_chain": upstream_freeze_chain,
            "depends_on_ledgers": depends_on_ledgers,
            "depends_on_paths": depends_on_paths,
        },
    }


def _sync_task_context_packs(
    *,
    package_root: Path,
    project_root: Path,
    feature: str,
    meta: Dict[str, str],
    enabled_modules: Set[str],
) -> int:
    generated_at = utc_now_iso()
    prototype_mode = (meta.get("prototype_mode") or "FRONTEND_AS_PROTOTYPE").strip()
    integration_profile = effective_integration_profile(meta)
    plan_topology = effective_plan_topology(meta)
    package_size_mode = effective_package_size_mode(meta)

    try:
        package_rel = str(package_root.relative_to(project_root)).replace("\\", "/")
    except Exception:
        package_rel = f"helloagents/plan/{package_root.name}"

    ssot_paths: List[str] = []
    for rel in _SSOT_REL_PATHS_FOR_CONTEXT:
        if (package_root / rel).exists():
            ssot_paths.append(rel)

    total_written = 0
    for module in _enabled_modules_in_order(enabled_modules):
        ledger_rel = _module_ledger_path(module)
        ledger_path = package_root / ledger_rel
        rows = _read_ledger_rows(ledger_path)
        if not rows:
            continue

        ledger_id = _ledger_id_from_ledger_rel(ledger_rel) or (rows[0].get("ledger_id") or "").strip() or module
        lane = (rows[0].get("lane") or "").strip()

        by_node: Dict[str, Dict[str, str]] = {}
        task_node_ids: List[str] = []
        for row in rows:
            task_node_id = (row.get("task_node_id") or "").strip()
            if not task_node_id or task_node_id in FREEZE_REF_PLACEHOLDERS:
                continue
            by_node[task_node_id] = row
            task_node_ids.append(task_node_id)

        if not by_node:
            continue

        ctx_dir = package_root / "outputs" / "task-context" / Path(ledger_id)
        ctx_dir.mkdir(parents=True, exist_ok=True)
        expected_files = {f"{tid}.json" for tid in by_node.keys()}
        if ctx_dir.exists():
            for p in ctx_dir.glob("*.json"):
                if p.name not in expected_files:
                    try:
                        p.unlink()
                    except Exception:
                        pass

        for task_node_id in task_node_ids:
            row = by_node.get(task_node_id)
            if not isinstance(row, dict):
                continue

            parts = [p for p in task_node_id.split(".") if p]
            ancestor_ids = [".".join(parts[:i]) for i in range(1, len(parts))] if len(parts) > 1 else []
            ancestors: List[Dict[str, str]] = []
            for aid in ancestor_ids:
                arow = by_node.get(aid)
                if not isinstance(arow, dict):
                    continue
                ancestors.append(arow)

            depends_on_paths: List[Dict[str, str]] = []
            depends_on_list = _split_multi_keep_order(
                (row.get("depends_on_ledgers") or "").strip(),
                placeholders=DEPENDS_ON_PLACEHOLDERS,
            )
            for dep in depends_on_list:
                dep_id = dep.strip().replace("\\", "/").strip("/")
                if not dep_id:
                    continue
                dep_csv = f"ledgers/{dep_id}/ledger.csv"
                if not (package_root / dep_csv).exists():
                    continue
                depends_on_paths.append(
                    {
                        "ledger_id": dep_id,
                        "ledger_csv": dep_csv,
                        "task_slice_md": _task_slice_md_for_ledger_id(dep_id),
                    }
                )

            payload = _task_context_pack_payload_v1(
                feature=feature,
                generated_at=generated_at,
                package_rel=package_rel,
                plan_topology=plan_topology,
                integration_profile=integration_profile,
                prototype_mode=prototype_mode,
                package_size_mode=package_size_mode,
                ledger_id=ledger_id,
                lane=lane,
                task_row=row,
                ancestors=ancestors,
                ssot_paths=ssot_paths,
                depends_on_paths=depends_on_paths,
            )
            ctx_rel = _task_context_pack_rel_path(ledger_id=ledger_id, task_node_id=task_node_id)
            out_path = package_root / ctx_rel
            raw_json = json.dumps(payload, ensure_ascii=False, indent=2)
            write_text(out_path, raw_json, overwrite=True)
            total_written += 1

    return total_written


def _module_ledger_path(module: str) -> str:
    if module.startswith("data/"):
        return f"ledgers/{module}/ledger.csv"
    if module.startswith("ui/"):
        return f"ledgers/{module}/ledger.csv"
    if module.startswith("frontend/"):
        return f"ledgers/{module}/ledger.csv"
    if module.startswith("backend/"):
        return f"ledgers/{module}/ledger.csv"
    if module.startswith("integration/"):
        return f"ledgers/{module}/ledger.csv"
    if module.startswith("test/"):
        return f"ledgers/{module}/ledger.csv"
    return f"ledgers/{module}/ledger.csv"


def _module_task_slice_path(module: str) -> str:
    lane, name = module.split("/", 1)
    return f"outputs/tasks/{lane}/{name}-task.md"


def _enabled_modules_in_order(enabled_modules: Set[str]) -> List[str]:
    present = [m for m in MODULE_ORDER if m in enabled_modules]
    extra = sorted([m for m in enabled_modules if m not in MODULE_ORDER])
    return present + extra


STAGE_DEFINITIONS: List[Tuple[str, str]] = [
    ("A", "需求真相源落盘冻结"),
    ("B", "产品 PRD 澄清与冻结"),
    ("C", "需求范围数据模型与 Schema 基线冻结"),
    ("D", "数据交互业务模型冻结"),
    ("E", "按意图生成可选实现模块"),
    ("F", "按模块执行前端静态页 / 后端实现 / 原型静态页"),
    ("G", "生成并执行前后端对接文档与任务"),
    ("H", "生成并执行测试验收任务"),
]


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
    flags["C"] = (
        "tracks/product/requirement-source.md" in schema and "tracks/product/prd.md" in schema
    )
    flags["D"] = (
        "tracks/product/requirement-source.md" in model and "tracks/data/schema-baseline.md" in model
    )
    return flags


def _ledger_done_total(summary: Dict[str, object]) -> Tuple[int, int]:
    total = int(summary.get("total") or 0)
    counts = summary.get("counts") or {}
    done = int(counts.get("DONE", 0)) + int(counts.get("SKIPPED", 0))
    return done, total


def _is_ledger_complete(summary: Dict[str, object]) -> bool:
    done, total = _ledger_done_total(summary)
    return total > 0 and done == total


def _format_state_rows(rows: Sequence[Dict[str, str]], state: str, limit: int = 3) -> str:
    items: List[str] = []
    for row in rows:
        if (row.get("state") or "").strip() != state:
            continue
        task_id = (row.get("task_id") or "[?]").strip() or "[?]"
        task_node_id = (row.get("task_node_id") or "[?]").strip() or "[?]"
        notes = (row.get("notes") or "").strip() or "[?]"
        items.append(f"`{task_id}` `{task_node_id}` {notes}")
    if not items:
        return ""
    if len(items) > limit:
        return "; ".join(items[:limit]) + f"; ...(+{len(items) - limit})"
    return "; ".join(items)


FREEZE_REF_PLACEHOLDERS = {"", "[?]", "TBD"}


def _task_node_depth(task_node_id: str) -> int:
    v = (task_node_id or "").strip()
    if v in FREEZE_REF_PLACEHOLDERS:
        return 0
    parts = v.split(".")
    if any(not p for p in parts):
        return 0
    return len(parts)


def _extract_anchor_freeze_refs(value: str) -> List[str]:
    v = (value or "").strip()
    if v in FREEZE_REF_PLACEHOLDERS:
        return []
    raw_parts = [p.strip() for p in re.split(r"[|,]", v)]
    anchors: List[str] = []
    for part in raw_parts:
        if not part or part in FREEZE_REF_PLACEHOLDERS:
            continue
        if "#" not in part:
            continue
        before, anchor = part.split("#", 1)
        if before.strip() and anchor.strip():
            anchors.append(part)
    seen: Set[str] = set()
    uniq: List[str] = []
    for item in anchors:
        if item in seen:
            continue
        seen.add(item)
        uniq.append(item)
    return uniq


def _generate_task_auto_block(
    package_root: Path, feature: str, meta: Dict[str, str], enabled_modules: Set[str]
) -> List[str]:
    delivery_intent = (meta.get("delivery_intent") or "FULLSTACK").strip()
    prototype_mode = (meta.get("prototype_mode") or "FRONTEND_AS_PROTOTYPE").strip()
    integration_profile = effective_integration_profile(meta)
    plan_topology = effective_plan_topology(meta)
    package_size_mode = effective_package_size_mode(meta)
    phase_raw = (meta.get("phase") or "").strip()
    phase = normalize_phase(phase_raw, default="H") if phase_raw else "H"
    requirement_score_raw = (meta.get("requirement_score") or "").strip()
    requirement_score = parse_requirement_score(requirement_score_raw)
    enabled_task_modules = (meta.get("enabled_task_modules") or "auto").strip()
    execution_master = (meta.get("execution_master") or "LEDGER_MASTER").strip()

    ssot_flags = _ssot_stage_flags(package_root)
    ssot_done = sum(1 for k in ("A", "B", "C", "D") if ssot_flags.get(k))
    score_display = requirement_score_raw or ("[?]" if phase_raw else "（legacy 未启用）")
    score_ok = requirement_score is not None and requirement_score >= 9

    module_summaries: Dict[str, Dict[str, object]] = {}
    for module in enabled_modules:
        module_summaries[module] = _read_ledger_summary(package_root / _module_ledger_path(module))

    impl_modules = {"ui/prototype", "ui/frontend-prototype", "frontend/static", "backend/implementation"}
    enabled_impl_modules = [m for m in _enabled_modules_in_order(enabled_modules) if m in impl_modules]
    stage_e_done = bool(enabled_impl_modules)
    stage_f_done = stage_e_done and all(_is_ledger_complete(module_summaries.get(m, {})) for m in enabled_impl_modules)

    stage_g_done = False
    if delivery_intent != "FULLSTACK":
        stage_g_done = True
    elif "integration/fe-be" in enabled_modules:
        stage_g_done = _is_ledger_complete(module_summaries.get("integration/fe-be", {}))

    expected_test_by_intent = {
        "FULLSTACK": "test/integration-acceptance",
        "FRONTEND_ONLY": "test/frontend-acceptance",
        "BACKEND_ONLY": "test/backend-acceptance",
    }
    expected_test = expected_test_by_intent.get(delivery_intent, "test/integration-acceptance")
    stage_h_done = expected_test in enabled_modules and _is_ledger_complete(module_summaries.get(expected_test, {}))
    stage_4_enabled = "meta/final-review" in enabled_modules
    stage_4_done = stage_4_enabled and _is_ledger_complete(module_summaries.get("meta/final-review", {}))

    lines: List[str] = []
    lines.append("> 自动生成区块：由 `scripts/harden_package.py` 刷新；不要在本区块内手工维护状态。")
    lines.append(f"> generated_at: {utc_now_iso()}")
    lines.append("")
    lines.append(f"- manifest：`manifest.md`")
    lines.append(f"- @execution_master：`{execution_master}`")
    lines.append(f"- @delivery_intent：`{delivery_intent}`")
    lines.append(f"- @prototype_mode：`{prototype_mode}`")
    lines.append(f"- @phase：`{phase}`")
    lines.append(f"- @requirement_score：`{score_display}`（门禁：进入阶段 E+ 需 >=9）")
    lines.append(f"- @enabled_task_modules：`{enabled_task_modules}`")
    lines.append(f"- @integration_profile：`{integration_profile}`")
    lines.append(f"- @plan_topology：`{plan_topology}`")
    lines.append(f"- @package_size_mode：`{package_size_mode}`")
    lines.append("- plan-tree：`outputs/plan-tree.html`")
    lines.append("")
    if execution_master != "LEDGER_MASTER":
        lines.append("[!] 当前非 LEDGER_MASTER：本区块仅做结构索引，不做进度汇总。")
        lines.append("")

    lines.append("## 阶段（A-H）")
    lines.append(f"- SSOT 完成度（引用链校验）：{ssot_done}/4；需求评分：{score_display}；评分门禁：{'PASS' if score_ok else 'FAIL'}")
    for code, title in STAGE_DEFINITIONS:
        done = False
        if code in {"A", "B", "C", "D"}:
            done = bool(ssot_flags.get(code))
        elif code == "E":
            done = stage_e_done and score_ok and ssot_done == 4
        elif code == "F":
            done = stage_f_done
        elif code == "G":
            done = stage_g_done
        elif code == "H":
            done = stage_h_done
        box = "x" if done else " "
        suffix = ""
        if code == "G" and delivery_intent != "FULLSTACK":
            suffix = f"（{delivery_intent} 可跳过）"
        lines.append(f"- [{box}] 阶段 {code}：{title}{suffix}")

    lines.append("")
    lines.append("## 阶段（用户视图 1-4）")
    stage_1_user_done = ssot_done == 4 and score_ok
    fe_complete = "frontend/static" in enabled_modules and _is_ledger_complete(module_summaries.get("frontend/static", {}))
    be_complete = "backend/implementation" in enabled_modules and _is_ledger_complete(
        module_summaries.get("backend/implementation", {})
    )
    if delivery_intent == "FULLSTACK":
        stage_2_user_done = fe_complete and be_complete
    elif delivery_intent == "FRONTEND_ONLY":
        stage_2_user_done = fe_complete
    elif delivery_intent == "BACKEND_ONLY":
        stage_2_user_done = be_complete
    else:
        stage_2_user_done = False
    stage_3_user_done = stage_h_done
    stage_4_user_done = stage_4_done

    lines.append(f"- [{('x' if stage_1_user_done else ' ')}] 阶段1：SSOT 前置条件（引用链 + 评分门禁）")
    lines.append(f"- [{('x' if stage_2_user_done else ' ')}] 阶段2：UI / 前端实现 / 后端实现（按需）")
    lines.append(f"- [{('x' if stage_3_user_done else ' ')}] 阶段3：前后端对接 / 测试验收（含可提前的单端验收）")
    box4 = "x" if stage_4_user_done else " "
    suffix4 = "" if stage_4_enabled else "（可选：显式要求才生成）"
    lines.append(f"- [{box4}] 阶段4：总验收审查{suffix4}")

    lines.append("")
    lines.append("### 下一步（建议）")
    if ssot_done < 4:
        lines.append(
            f'- 先补齐 SSOT 引用链，并运行 `python "<path-to-skill>/scripts/validate_package.py" {package_root.name} --path "<project-root>"` 通过硬门禁。'
        )
    elif not score_ok:
        lines.append("- 在 `manifest.md` 填写 `@requirement_score`（>=9）后，才进入阶段 E（可选模块生成）。")
    elif not stage_e_done:
        lines.append("- 进入阶段 E：选择并启用可选实现模块（`ui/*`、`frontend/static`、`backend/implementation`），然后重新 harden。")
    elif not stage_f_done:
        lines.append("- 进入阶段 F：按模块执行台账，把任务推进到 DONE/SKIPPED。")
    elif delivery_intent == "FULLSTACK" and "integration/fe-be" not in enabled_modules:
        early_suggest: List[str] = []
        if "frontend/static" in enabled_modules and "test/frontend-acceptance" not in enabled_modules:
            early_suggest.append("test_frontend")
        if "backend/implementation" in enabled_modules and "test/backend-acceptance" not in enabled_modules:
            early_suggest.append("test_backend")
        if early_suggest:
            suggest = ",".join(early_suggest)
            lines.append(
                f'- （可选）先生成单端验收台账（不依赖联调）：`python "<path-to-skill>/scripts/continue_package.py" {package_root.name} --path "<project-root>" --select {suggest} --apply`'
            )
        lines.append("- 进入阶段 G：前端+后端都完成后，启用 `integration/fe-be` 并 harden 生成 handoff/对接任务。")
    elif delivery_intent == "FULLSTACK" and not stage_g_done:
        lines.append("- 推进 `integration/fe-be` 台账到完成，再进入阶段 H（联调验收）。")
    elif expected_test not in enabled_modules:
        lines.append(f"- 进入阶段 H：启用 `{expected_test}` 并 harden 生成测试验收台账。")
    elif not stage_h_done:
        lines.append(f"- 推进 `{expected_test}` 台账到完成，并回填 release-gate 证据。")
    elif stage_4_enabled and not stage_4_done:
        lines.append("- （可选）推进 `meta/final-review` 台账到完成，输出总验收审查结论。")
    elif not stage_4_enabled:
        lines.append("- （可选）如需总验收审查，可显式启用 `meta/final-review`（门禁：阶段3测试台账需完成）。")
    lines.append("")

    lines.append("## SSOT（硬门禁）")
    lines.append("- `tracks/product/requirement-source.md`")
    lines.append("- `tracks/product/prd.md`")
    lines.append("- `tracks/data/schema-baseline.md`")
    lines.append("- `tracks/data/interaction-model.md`")
    lines.append("")
    lines.append("## 可执行模块（按 manifest）")
    for module in _enabled_modules_in_order(enabled_modules):
        ledger_rel = _module_ledger_path(module)
        task_rel = _module_task_slice_path(module)
        ledger_summary = module_summaries.get(module, _read_ledger_summary(package_root / ledger_rel))
        ws = (ledger_summary.get("write_scope") or "").strip() or "[?]"
        done, total = _ledger_done_total(ledger_summary)
        progress = f"{done}/{total}" if total else "[?]"
        title = _module_title_zh(module, prototype_mode=prototype_mode)
        label = f"`{module}`（{title}）" if title else f"`{module}`"
        lines.append(f"- {label}：`{task_rel}` / `{ledger_rel}`（progress={progress}, write_scope={ws}）")

    if execution_master == "LEDGER_MASTER":
        if plan_topology == "TREE":
            lines.append("")
            lines.append("## 模块冻结联动摘要（TREE 深层）")
            any_deep = False
            for module in _enabled_modules_in_order(enabled_modules):
                ledger_rel = _module_ledger_path(module)
                rows = _read_ledger_rows(package_root / ledger_rel)
                deep_tasks = 0
                anchored_tasks = 0
                missing_anchor_tasks = 0
                anchor_counts: Dict[str, int] = {}
                for row in rows:
                    task_node_id = (row.get("task_node_id") or "").strip()
                    if _task_node_depth(task_node_id) < 3:
                        continue
                    any_deep = True
                    deep_tasks += 1
                    upstream_freeze_refs = (row.get("upstream_freeze_refs") or "").strip()
                    anchors = _extract_anchor_freeze_refs(upstream_freeze_refs)
                    if anchors:
                        anchored_tasks += 1
                        for anchor in anchors:
                            anchor_counts[anchor] = int(anchor_counts.get(anchor, 0)) + 1
                    else:
                        missing_anchor_tasks += 1
                if deep_tasks <= 0:
                    continue
                preview = ""
                if anchor_counts:
                    top = sorted(anchor_counts.items(), key=lambda kv: (-kv[1], kv[0]))[:3]
                    items = ", ".join([f"`{k}`×{v}" for k, v in top])
                    extra = f", ...(+{len(anchor_counts) - len(top)})" if len(anchor_counts) > len(top) else ""
                    preview = f"；anchors: {items}{extra}"
                lines.append(
                    f"- `{module}`：deep_tasks={deep_tasks} anchored={anchored_tasks} "
                    f"missing_anchor={missing_anchor_tasks}{preview}"
                )
            if not any_deep:
                lines.append("- （无 depth>=3 的 task_node_id）")

        lines.append("")
        lines.append("## DOING / BLOCKED（摘要，按 ledger）")
        any_rows = False
        for module in _enabled_modules_in_order(enabled_modules):
            ledger_rel = _module_ledger_path(module)
            rows = _read_ledger_rows(package_root / ledger_rel)
            doing = _format_state_rows(rows, "DOING")
            blocked = _format_state_rows(rows, "BLOCKED")
            if not doing and not blocked:
                continue
            any_rows = True
            parts: List[str] = []
            if doing:
                parts.append(f"DOING={doing}")
            if blocked:
                parts.append(f"BLOCKED={blocked}")
            lines.append(f"- `{module}`：{'；'.join(parts)}")
        if not any_rows:
            lines.append("- （无）")

        lines.append("")
        lines.append("## Wave 分组（ledger 级别，自动生成）")
        ledger_ids: List[str] = []
        ledger_deps: Dict[str, Set[str]] = {}
        depends_on_inconsistency_msgs: List[str] = []
        for module in _enabled_modules_in_order(enabled_modules):
            ledger_rel = _module_ledger_path(module)
            ledger_id = ledger_rel.replace("ledgers/", "").replace("/ledger.csv", "")
            rows = _read_ledger_rows(package_root / ledger_rel)
            deps_union, unique_keys, samples = _collect_dep_union_and_samples(rows)
            ledger_ids.append(ledger_id)
            ledger_deps[ledger_id] = deps_union
            if unique_keys > 1 and len(samples) >= 2:
                depends_on_inconsistency_msgs.append(
                    f"`{ledger_id}`: depends_on_ledgers 行口径不一致（unique={unique_keys}），示例：{samples[0]}；{samples[1]}"
                )

        if not ledger_ids:
            lines.append("- （无台账）")
        else:
            present = set(ledger_ids)
            missing_dep_edges: List[str] = []
            deps_in_nodes: Dict[str, Set[str]] = {}
            missing_by_src: Dict[str, Set[str]] = {}
            for src in ledger_ids:
                deps = ledger_deps.get(src, set())
                deps_in_nodes[src] = {d for d in deps if d in present}
                missing = {d for d in deps if d not in present}
                missing_by_src[src] = missing
                for dep in sorted(missing):
                    missing_dep_edges.append(f"{src}->{dep}")

            waves: List[List[str]] = []
            done: Set[str] = set()
            remaining: Set[str] = set(ledger_ids)
            while True:
                ready = [
                    n
                    for n in ledger_ids
                    if n in remaining and not missing_by_src.get(n) and deps_in_nodes.get(n, set()).issubset(done)
                ]
                if not ready:
                    break
                waves.append(ready)
                for n in ready:
                    remaining.remove(n)
                    done.add(n)

            wave_no = 1
            for wave in waves:
                items = ", ".join([f"`{n}`" for n in wave])
                lines.append(f"- Wave {wave_no}：{items}")
                wave_no += 1

            unresolved = [n for n in ledger_ids if n in remaining]
            if unresolved:
                items = ", ".join([f"`{n}`" for n in unresolved])
                lines.append(f"- Unresolved：{items}")

            if missing_dep_edges:
                sample = ", ".join(missing_dep_edges[:6])
                more = " ..." if len(missing_dep_edges) > 6 else ""
                lines.append(
                    f"- [!] depends_on_ledgers 指向不存在台账（count={len(missing_dep_edges)}），示例：{sample}{more}"
                )

            cycle_nodes = _cycle_nodes_in_graph(deps_in_nodes)
            if cycle_nodes:
                nodes = ", ".join([f"`{n}`" for n in sorted(cycle_nodes)])
                lines.append(f"- [!] depends_on_ledgers 存在循环依赖（nodes={nodes}）")

            for msg in depends_on_inconsistency_msgs:
                lines.append(f"- [!] {msg}")

        lines.append("")
        lines.append("## 并行认领建议（基于 write_scope，自动生成）")
        lines.append(
            "- 提示：同 wave 内“不同 ledger”默认可并行认领执行；共享文件（`outputs/task.md`、`manifest.md`、"
            "`tracks/acceptance/release-gate.md`）仅主控会话串行回写。"
        )

        if not ledger_ids:
            lines.append("- （无台账）")
        else:
            present = set(ledger_ids)
            deps_in_nodes = {src: {d for d in ledger_deps.get(src, set()) if d in present} for src in ledger_ids}
            missing_by_src = {src: {d for d in ledger_deps.get(src, set()) if d not in present} for src in ledger_ids}
            waves: List[List[str]] = []
            done: Set[str] = set()
            remaining: Set[str] = set(ledger_ids)
            while True:
                ready = [
                    n
                    for n in ledger_ids
                    if n in remaining and not missing_by_src.get(n) and deps_in_nodes.get(n, set()).issubset(done)
                ]
                if not ready:
                    break
                waves.append(ready)
                for n in ready:
                    remaining.remove(n)
                    done.add(n)
            unresolved = [n for n in ledger_ids if n in remaining]

            ledger_scopes: Dict[str, List[str]] = {}
            unknown_scope_ledgers: List[str] = []
            for ledger_id in ledger_ids:
                ledger_rel = f"ledgers/{ledger_id}/ledger.csv"
                summary = _read_ledger_summary(package_root / ledger_rel)
                ws_raw = (summary.get("write_scope") or "").strip()
                items = _split_write_scope_items(ws_raw)
                ledger_scopes[ledger_id] = items
                if not items:
                    unknown_scope_ledgers.append(ledger_id)

            conflicts: Dict[str, Set[str]] = {lid: set() for lid in ledger_ids}
            conflict_samples: List[str] = []
            for i in range(len(ledger_ids)):
                for j in range(i + 1, len(ledger_ids)):
                    a = ledger_ids[i]
                    b = ledger_ids[j]
                    a_items = ledger_scopes.get(a, [])
                    b_items = ledger_scopes.get(b, [])
                    if not a_items or not b_items:
                        continue
                    overlap = _first_scope_overlap(a_items, b_items)
                    if not overlap:
                        continue
                    conflicts[a].add(b)
                    conflicts[b].add(a)
                    if len(conflict_samples) < 6:
                        left, right = overlap
                        conflict_samples.append(f"{a}<->{b}（overlap={left} vs {right}）")

            # 保守：write_scope 未给出/占位符时，不建议并行认领该 ledger（视为与所有 ledger 冲突）。
            for lid in unknown_scope_ledgers:
                for other in ledger_ids:
                    if other == lid:
                        continue
                    conflicts[lid].add(other)
                    conflicts[other].add(lid)

            wave_no = 1
            for wave in waves:
                groups = _group_non_conflicting(wave, conflicts)
                parts = []
                for idx, group in enumerate(groups, start=1):
                    items = ", ".join([f"`{n}`" for n in group])
                    parts.append(f"组{idx}：{items}")
                lines.append(f"- Wave {wave_no}：" + "；".join(parts))
                wave_no += 1

            if unresolved:
                items = ", ".join([f"`{n}`" for n in unresolved])
                lines.append(f"- Unresolved：{items}（存在 missing/cycle 依赖，建议先修 depends_on_ledgers）")

            if unknown_scope_ledgers:
                items = ", ".join([f"`{n}`" for n in unknown_scope_ledgers])
                lines.append(
                    f"- [!] write_scope 缺失/占位符（count={len(unknown_scope_ledgers)}）：{items}（并行建议已按保守策略处理）"
                )

            if conflict_samples:
                more = " ..." if sum(len(v) for v in conflicts.values()) // 2 > len(conflict_samples) else ""
                sample = ", ".join(conflict_samples)
                lines.append(f"- [!] write_scope 存在冲突（sample）：{sample}{more}")

    if "integration/fe-be" in enabled_modules:
        lines.append("")
        lines.append("## 对接交付物（条件）")
        lines.append("- `outputs/integration/fe-be-handoff.md`（由对接台账产出/维护）")

    return lines


def _generate_ledgers_index_auto_block(
    package_root: Path, feature: str, meta: Dict[str, str], enabled_modules: Set[str]
) -> List[str]:
    execution_master = (meta.get("execution_master") or "LEDGER_MASTER").strip()

    lines: List[str] = []
    lines.append("> 自动生成区块：由 `scripts/harden_package.py` 刷新。")
    lines.append(f"> generated_at: {utc_now_iso()}")
    lines.append("")
    lines.append(f"- @execution_master：`{execution_master}`")
    lines.append("")
    lines.append("## 台账清单（enabled）")
    for module in _enabled_modules_in_order(enabled_modules):
        ledger_rel = _module_ledger_path(module)
        ledger_summary = _read_ledger_summary(package_root / ledger_rel)
        ws = (ledger_summary.get("write_scope") or "").strip() or "[?]"
        total = int(ledger_summary.get("total") or 0)
        counts = ledger_summary.get("counts") or {}
        done = int(counts.get("DONE", 0)) + int(counts.get("SKIPPED", 0))
        progress = f"{done}/{total}" if total else "[?]"
        lines.append(f"- `{ledger_rel}`（module=`{module}`, progress={progress}, write_scope={ws}）")
    return lines


def _escape_html(text: str) -> str:
    return (
        (text or "")
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
        .replace("'", "&#39;")
    )


def _state_class(state: str) -> str:
    value = (state or "").strip().upper() or "UNKNOWN"
    return value.replace(" ", "_")


def _read_ledger_rows_with_header(ledger_path: Path) -> Tuple[List[str], List[Dict[str, str]]]:
    if not ledger_path.exists():
        return [], []
    with ledger_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        header = list(reader.fieldnames or [])
        rows = [dict(r) for r in reader]
    return header, rows


def _parse_req_list_items_for_plan_tree(
    requirement_source_md: str,
) -> Tuple[List[Dict[str, object]], str, List[str]]:
    """解析 `tracks/product/requirement-source.md` 中的 HA_REQ_LIST 区块。

    返回：
    - items: [{"num": 1, "id": "REQ-001", "label": "xxx"}, ...]
    - skip_reason: "" | "no_req_list_found" | "empty_req_list"
    - warnings: 用于 UI 显示的提示（不作为硬失败）
    """
    lines = (requirement_source_md or "").splitlines()
    begin_idx = next((i for i, l in enumerate(lines) if (l or "").strip() == HA_REQ_LIST_BEGIN), -1)
    if begin_idx < 0:
        return [], "no_req_list_found", []

    end_idx = next((i for i, l in enumerate(lines) if i > begin_idx and (l or "").strip() == HA_REQ_LIST_END), -1)
    if end_idx < 0 or end_idx <= begin_idx:
        return [], "no_req_list_found", []

    items: List[Dict[str, object]] = []
    warnings: List[str] = []
    seen: Set[int] = set()
    for line in lines[begin_idx + 1 : end_idx]:
        m = REQ_LIST_LINE_RE.match(line or "")
        if not m:
            continue
        req_id = (m.group("id") or "").upper()
        num = int(m.group("num") or "0")
        if num in seen:
            warnings.append(f"HA_REQ_LIST 重复 REQ：{req_id}")
            continue
        seen.add(num)
        label = ""
        if ":" in (line or ""):
            label = (line.split(":", 1)[1] or "").strip()
        items.append({"num": num, "id": req_id, "label": label})

    if not items:
        return [], "empty_req_list", warnings
    return items, "", warnings


def _task_key_for_plan_tree(*, ledger_rel: str, task_node_id: str) -> str:
    return f"{ledger_rel}#{task_node_id}"


def _json_dumps_for_html(data: object) -> str:
    raw = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    # 防止 JSON 中意外出现 `</script>` 导致 script 标签被截断。
    return raw.replace("</", "<\\/")


def _collect_ledger_tasks_for_plan_tree(
    *,
    package_root: Path,
    module: str,
    ledger_rel: str,
    req_by_num: Dict[int, str],
) -> Tuple[List[str], Dict[str, Dict[str, object]], List[str], int, int]:
    ledger_path = package_root / ledger_rel
    header, rows = _read_ledger_rows_with_header(ledger_path)

    required = {"task_node_id", "task_id", "state", "notes", "traceId"}
    errors: List[str] = []
    missing_cols = sorted([c for c in required if c not in {h.strip() for h in header}])
    if not ledger_path.exists():
        errors.append(f"缺少台账文件：{ledger_rel}")
    elif not header:
        errors.append(f"台账缺少表头：{ledger_rel}")
    elif missing_cols:
        errors.append(f"台账缺少列：{ledger_rel}（missing={', '.join(missing_cols)}）")
    elif not rows:
        errors.append(f"台账为空：{ledger_rel}")
    if errors:
        return [], {}, errors, 0, 0

    done_states = {"DONE", "SKIPPED"}
    done = sum(1 for r in rows if (r.get("state") or "").strip().upper() in done_states)
    total = len(rows)

    order: List[str] = []
    tasks: Dict[str, Dict[str, object]] = {}
    lid = _ledger_id_from_ledger_rel(ledger_rel) or module
    for row in rows:
        task_node_id = (row.get("task_node_id") or "").strip()
        if not task_node_id:
            continue
        task_key = _task_key_for_plan_tree(ledger_rel=ledger_rel, task_node_id=task_node_id)
        task_id = (row.get("task_id") or "").strip()
        notes = (row.get("notes") or "").strip()
        state = (row.get("state") or "").strip().upper() or "TODO"
        trace_id = (row.get("traceId") or "").strip()
        evidence_id = (row.get("evidence_id") or "").strip()
        depends_on_ledgers = (row.get("depends_on_ledgers") or "").strip()
        upstream_freeze_refs = (row.get("upstream_freeze_refs") or "").strip()
        deliverable_refs = (row.get("deliverable_refs") or "").strip()
        write_scope = (row.get("write_scope") or "").strip()
        context_pack_path = _task_context_pack_rel_path(ledger_id=lid, task_node_id=task_node_id)

        (
            req_ids,
            unknown_req_tokens,
            anchor_tokens,
            _primary_req,
            _extra_reqs,
            _primary_anchor,
            _extra_anchors,
        ) = parse_trace_id(trace_id, req_by_num=req_by_num)

        hay_parts = [
            module,
            ledger_rel,
            task_node_id,
            task_id,
            notes,
            trace_id,
            evidence_id,
            *req_ids,
            *unknown_req_tokens,
            *anchor_tokens,
            depends_on_ledgers,
            upstream_freeze_refs,
            deliverable_refs,
            write_scope,
            context_pack_path,
        ]
        hay = " ".join([p for p in hay_parts if (p or "").strip()])

        tasks[task_key] = {
            "kind": "task",
            "label": task_node_id,
            "sublabel": notes,
            "notes": notes,
            "module": module,
            "ledger_rel": ledger_rel,
            "task_id": task_id,
            "state": state,
            "traceId": trace_id,
            "req_ids": req_ids,
            "unknown_req_tokens": unknown_req_tokens,
            "anchor_tokens": anchor_tokens,
            "evidence_id": evidence_id,
            "depends_on_ledgers": depends_on_ledgers,
            "upstream_freeze_refs": upstream_freeze_refs,
            "deliverable_refs": deliverable_refs,
            "write_scope": write_scope,
            "context_pack_path": context_pack_path,
            "hay": hay,
            "children": [],
        }
        order.append(task_key)

    return order, tasks, [], done, total


def _task_node_for_group_view(task: Dict[str, object]) -> Dict[str, object]:
    node = dict(task)
    module = str(task.get("module") or "").strip()
    notes = str(task.get("notes") or "").strip()
    node["children"] = []
    node["sublabel"] = f"[{module}] {notes}".strip() if module else notes
    return node


def _build_module_view_vm(
    *,
    tasks: Dict[str, Dict[str, object]],
    tasks_order_by_ledger: Dict[str, List[str]],
    module_progress: Dict[str, Tuple[int, int, str]],
    enabled_modules: Set[str],
    prototype_mode: str,
    plan_topology: str,
) -> Dict[str, object]:
    root_id = "module:root"
    nodes: Dict[str, Dict[str, object]] = {root_id: {"kind": "root", "label": "module", "children": []}}

    for module in _enabled_modules_in_order(enabled_modules):
        group_id = f"module:{module}"
        title_zh = _module_title_zh(module, prototype_mode=prototype_mode) or module
        done, total, ledger_rel = module_progress.get(module, (0, 0, _module_ledger_path(module)))
        progress = f"{done}/{total}" if total else "0/0"
        nodes[group_id] = {
            "kind": "group",
            "label": f"{module}（{title_zh}）",
            "sublabel": f"ledger: {ledger_rel} · progress: {progress}",
            "children": [],
            "hay": f"{module} {title_zh} {ledger_rel} {progress}",
        }
        nodes[root_id]["children"].append(group_id)

        ledger_order = tasks_order_by_ledger.get(ledger_rel, [])
        if not ledger_order:
            continue

        ledger_tasks = [k for k in ledger_order if k in tasks]
        for k in ledger_tasks:
            nodes[k] = dict(tasks[k])
            nodes[k]["children"] = []

        if plan_topology != "TREE":
            nodes[group_id]["children"] = ledger_tasks
            continue

        by_node_id = {str(nodes[k].get("label") or ""): k for k in ledger_tasks}
        roots: List[str] = []
        for k in ledger_tasks:
            task_node_id = str(nodes[k].get("label") or "")
            parent_node_id = task_node_id.rsplit(".", 1)[0] if "." in task_node_id else ""
            parent_key = by_node_id.get(parent_node_id) if parent_node_id else None
            if parent_key:
                nodes[parent_key]["children"].append(k)
            else:
                roots.append(k)
        nodes[group_id]["children"] = roots

    return {"root": root_id, "nodes": nodes, "xref_edges": []}


def _build_req_view_vm(
    *,
    tasks: Dict[str, Dict[str, object]],
    req_items: List[Dict[str, object]],
) -> Dict[str, object]:
    root_id = "req:root"
    nodes: Dict[str, Dict[str, object]] = {root_id: {"kind": "root", "label": "req", "children": []}}
    xref_edges: List[Dict[str, str]] = []

    group_ids: List[str] = []
    for item in req_items:
        req_id = str(item.get("id") or "").strip().upper()
        if not req_id:
            continue
        group_id = f"req:{req_id}"
        label = req_id
        desc = str(item.get("label") or "").strip()
        nodes[group_id] = {
            "kind": "group",
            "label": label,
            "sublabel": desc,
            "children": [],
            "hay": f"{label} {desc}".strip(),
        }
        group_ids.append(group_id)

    none_group_id = "req:__none__"
    nodes[none_group_id] = {
        "kind": "group",
        "label": "（无 REQ）",
        "sublabel": "",
        "children": [],
        "hay": "无 REQ no req",
    }
    group_ids.append(none_group_id)

    unknown_group_ids: List[str] = []

    def ensure_unknown_group(token: str) -> str:
        tid = str(token or "").strip().upper()
        gid = f"req:unknown:{tid}"
        if gid in nodes:
            return gid
        nodes[gid] = {
            "kind": "group",
            "label": tid,
            "sublabel": "（未在 HA_REQ_LIST 定义）",
            "children": [],
            "hay": f"{tid} 未定义 undefined",
        }
        unknown_group_ids.append(gid)
        return gid

    for task_key, task in tasks.items():
        req_ids = list(task.get("req_ids") or [])
        unknown = list(task.get("unknown_req_tokens") or [])

        if req_ids:
            primary_group = f"req:{req_ids[0]}"
        elif unknown:
            primary_group = ensure_unknown_group(unknown[0])
        else:
            primary_group = none_group_id

        if primary_group not in nodes:
            nodes[primary_group] = {
                "kind": "group",
                "label": primary_group.replace("req:", ""),
                "sublabel": "",
                "children": [],
                "hay": primary_group,
            }
            group_ids.append(primary_group)

        nodes[primary_group]["children"].append(task_key)
        nodes[task_key] = _task_node_for_group_view(task)

        extra_targets = []
        if len(req_ids) > 1:
            extra_targets.extend([f"req:{rid}" for rid in req_ids[1:]])
        extra_targets.extend([ensure_unknown_group(t) for t in unknown])

        seen = set([primary_group])
        for tgt in extra_targets:
            if tgt in seen:
                continue
            seen.add(tgt)
            xref_edges.append({"from": task_key, "to": tgt})

    nodes[root_id]["children"] = group_ids + sorted(unknown_group_ids)
    return {"root": root_id, "nodes": nodes, "xref_edges": xref_edges}


def _build_anchor_view_vm(*, tasks: Dict[str, Dict[str, object]]) -> Dict[str, object]:
    root_id = "anchor:root"
    nodes: Dict[str, Dict[str, object]] = {root_id: {"kind": "root", "label": "anchor", "children": []}}
    xref_edges: List[Dict[str, str]] = []

    none_group_id = "anchor:__none__"
    nodes[none_group_id] = {
        "kind": "group",
        "label": "（无锚点）",
        "sublabel": "",
        "children": [],
        "hay": "无锚点 no anchor",
    }

    anchors: Set[str] = set()
    for task in tasks.values():
        for a in list(task.get("anchor_tokens") or []):
            if str(a or "").strip():
                anchors.add(str(a).strip().upper())

    anchor_group_ids: List[str] = []
    for token in sorted(anchors):
        gid = f"anchor:{token}"
        nodes[gid] = {
            "kind": "group",
            "label": token,
            "sublabel": "",
            "children": [],
            "hay": token,
        }
        anchor_group_ids.append(gid)

    for task_key, task in tasks.items():
        anchor_tokens = [str(a).strip().upper() for a in list(task.get("anchor_tokens") or []) if str(a or "").strip()]
        primary = anchor_tokens[0] if anchor_tokens else ""
        primary_group = f"anchor:{primary}" if primary else none_group_id
        nodes[primary_group]["children"].append(task_key)
        nodes[task_key] = _task_node_for_group_view(task)

        for extra in anchor_tokens[1:]:
            xref_edges.append({"from": task_key, "to": f"anchor:{extra}"})

    nodes[root_id]["children"] = [*anchor_group_ids, none_group_id]
    return {"root": root_id, "nodes": nodes, "xref_edges": xref_edges}


def _build_task_id_view_vm(*, tasks: Dict[str, Dict[str, object]]) -> Dict[str, object]:
    root_id = "task_id:root"
    nodes: Dict[str, Dict[str, object]] = {root_id: {"kind": "root", "label": "task_id", "children": []}}

    none_group_id = "task_id:__none__"
    groups: Dict[str, Dict[str, object]] = {
        none_group_id: {
            "kind": "group",
            "label": "（无 task_id）",
            "sublabel": "",
            "children": [],
            "hay": "无 task_id no task_id",
        }
    }

    for task_key, task in tasks.items():
        tid = str(task.get("task_id") or "").strip()
        gid = f"task_id:{tid}" if tid else none_group_id
        if gid not in groups:
            groups[gid] = {
                "kind": "group",
                "label": tid,
                "sublabel": "",
                "children": [],
                "hay": tid,
            }
        groups[gid]["children"].append(task_key)
        nodes[task_key] = _task_node_for_group_view(task)

    ordered = [g for g in sorted(groups.keys()) if g != none_group_id]
    ordered.append(none_group_id)
    nodes.update(groups)
    nodes[root_id]["children"] = ordered
    return {"root": root_id, "nodes": nodes, "xref_edges": []}


def _render_plan_tree_mindmap_html(
    package_root: Path,
    *,
    project_root: Path,
    feature: str,
    meta: Dict[str, str],
    enabled_modules: Set[str],
) -> Tuple[str, int]:
    prototype_mode = (meta.get("prototype_mode") or "FRONTEND_AS_PROTOTYPE").strip()
    integration_profile = effective_integration_profile(meta)
    plan_topology = effective_plan_topology(meta)
    package_size_mode = effective_package_size_mode(meta)
    phase_raw = (meta.get("phase") or "").strip()
    phase = normalize_phase(phase_raw, default="H") if phase_raw else "H"

    req_items: List[Dict[str, object]] = []
    req_warnings: List[str] = []
    req_by_num: Dict[int, str] = {}
    requirement_source_path = package_root / "tracks" / "product" / "requirement-source.md"
    if requirement_source_path.exists():
        items, skip_reason, warnings = _parse_req_list_items_for_plan_tree(read_text(requirement_source_path))
        req_items = items
        req_warnings = warnings
        if skip_reason:
            req_warnings.append(f"HA_REQ_LIST 未就绪：{skip_reason}")
        req_by_num = {int(it.get("num") or 0): str(it.get("id") or "").upper() for it in req_items if it.get("num")}
    else:
        req_warnings.append("缺少 requirement-source.md：tracks/product/requirement-source.md")

    tasks: Dict[str, Dict[str, object]] = {}
    tasks_order_by_ledger: Dict[str, List[str]] = {}
    module_progress: Dict[str, Tuple[int, int, str]] = {}
    ledger_errors: List[str] = []
    for module in _enabled_modules_in_order(enabled_modules):
        ledger_rel = _module_ledger_path(module)
        order, ledger_tasks, errors, done, total = _collect_ledger_tasks_for_plan_tree(
            package_root=package_root,
            module=module,
            ledger_rel=ledger_rel,
            req_by_num=req_by_num,
        )
        module_progress[module] = (done, total, ledger_rel)
        if errors:
            ledger_errors.extend(errors)
            continue
        tasks.update(ledger_tasks)
        tasks_order_by_ledger[ledger_rel] = order

    tasks_total = len(tasks)
    done_states = {"DONE", "SKIPPED"}
    tasks_done = sum(1 for t in tasks.values() if str(t.get("state") or "").strip().upper() in done_states)
    tasks_open = tasks_total - tasks_done

    tasks_missing_req = 0
    tasks_missing_anchor = 0
    tasks_missing_task_id = 0
    unknown_req_task_count: Dict[str, int] = {}
    req_coverage: Dict[str, int] = {}

    for task in tasks.values():
        req_ids = list(task.get("req_ids") or [])
        unknown = list(task.get("unknown_req_tokens") or [])
        anchors = list(task.get("anchor_tokens") or [])
        task_id = str(task.get("task_id") or "").strip()

        if not req_ids and not unknown:
            tasks_missing_req += 1
        if not anchors:
            tasks_missing_anchor += 1
        if not task_id:
            tasks_missing_task_id += 1

        for rid in req_ids:
            req_coverage[str(rid).upper()] = req_coverage.get(str(rid).upper(), 0) + 1
        for tok in unknown:
            key = str(tok).upper()
            unknown_req_task_count[key] = unknown_req_task_count.get(key, 0) + 1

    uncovered_req: List[str] = []
    for item in req_items:
        rid = str(item.get("id") or "").strip().upper()
        if not rid:
            continue
        if req_coverage.get(rid, 0) > 0:
            continue
        label = str(item.get("label") or "").strip()
        uncovered_req.append(f"{rid}: {label}".strip(": ").strip())

    unknown_req_tokens = [
        f"{tok}（{cnt}）" for tok, cnt in sorted(unknown_req_task_count.items(), key=lambda kv: (-kv[1], kv[0]))
    ]

    tree_topology_without_hierarchy = False
    if plan_topology == "TREE" and tasks_total:
        tree_topology_without_hierarchy = all("." not in str(t.get("label") or "") for t in tasks.values())

    pkg = str(package_root).replace("\\", "/")
    prj = str(project_root).replace("\\", "/")
    python_exe = str(Path(sys.executable).resolve()).replace("\\", "/")
    continue_script = str((Path(__file__).resolve().parent / "continue_package.py").resolve()).replace("\\", "/")
    tree_expand_cmd = "\n".join(
        [
            f'"{python_exe}" -B -X utf8 "{continue_script}" "{pkg}" --path "{prj}" --expand-tree all',
            f'"{python_exe}" -B -X utf8 "{continue_script}" "{pkg}" --path "{prj}" --expand-tree all --apply --yes',
        ]
    )

    data = {
        "version": "v2",
        "meta": {
            "feature": feature,
            "generated_at": utc_now_iso(),
            "phase": phase,
            "prototype_mode": prototype_mode,
            "integration_profile": integration_profile,
            "plan_topology": plan_topology,
            "package_size_mode": package_size_mode,
        },
        "stats": {
            "tasks_total": tasks_total,
            "tasks_open": tasks_open,
            "tasks_done": tasks_done,
            "tasks_missing_req": tasks_missing_req,
            "tasks_missing_anchor": tasks_missing_anchor,
            "tasks_missing_task_id": tasks_missing_task_id,
            "uncovered_req": uncovered_req,
            "unknown_req_tokens": unknown_req_tokens,
            "ledger_errors": [*req_warnings, *ledger_errors],
            "tree_topology_without_hierarchy": tree_topology_without_hierarchy,
            "tree_expand_suggest_cmd": tree_expand_cmd if tree_topology_without_hierarchy else "",
        },
        "views": {
            "module": _build_module_view_vm(
                tasks=tasks,
                tasks_order_by_ledger=tasks_order_by_ledger,
                module_progress=module_progress,
                enabled_modules=enabled_modules,
                prototype_mode=prototype_mode,
                plan_topology=plan_topology,
            ),
            "req": _build_req_view_vm(tasks=tasks, req_items=req_items),
            "anchor": _build_anchor_view_vm(tasks=tasks),
            "task_id": _build_task_id_view_vm(tasks=tasks),
        },
    }

    html = _render_from_template(
        "outputs-plan-tree-mindmap-template.html",
        {
            "FEATURE": feature,
            "GENERATED_AT": utc_now_iso(),
            "PLAN_TREE_DATA_JSON": _json_dumps_for_html(data),
        },
    )
    return html, len(ledger_errors)


def _build_task_tree(rows: List[Dict[str, str]], *, topology: str) -> List[Dict[str, object]]:
    nodes: Dict[str, Dict[str, object]] = {}
    order: List[str] = []
    for row in rows:
        task_node_id = (row.get("task_node_id") or "").strip()
        if not task_node_id:
            continue
        order.append(task_node_id)
        nodes[task_node_id] = {
            "task_node_id": task_node_id,
            "task_id": (row.get("task_id") or "").strip(),
            "notes": (row.get("notes") or "").strip(),
            "state": (row.get("state") or "").strip().upper() or "TODO",
            "traceId": (row.get("traceId") or "").strip(),
            "evidence_id": (row.get("evidence_id") or "").strip(),
            "children": [],
        }

    if topology != "TREE":
        return [nodes[k] for k in order if k in nodes]

    roots: List[Dict[str, object]] = []
    for task_node_id in order:
        node = nodes.get(task_node_id)
        if not node:
            continue
        parent_id = task_node_id.rsplit(".", 1)[0] if "." in task_node_id else ""
        parent = nodes.get(parent_id) if parent_id else None
        if parent:
            parent["children"].append(node)
        else:
            roots.append(node)
    return roots


def _render_task_tree_nodes(nodes: List[Dict[str, object]]) -> str:
    if not nodes:
        return "<div class=\"empty\">（无任务）</div>"

    def render_node(node: Dict[str, object]) -> str:
        children = list(node.get("children") or [])
        has_children = bool(children)
        state = str(node.get("state") or "TODO").strip().upper() or "TODO"
        task_node_id = str(node.get("task_node_id") or "").strip()
        task_id = str(node.get("task_id") or "").strip()
        notes = str(node.get("notes") or "").strip()
        trace_id = str(node.get("traceId") or "").strip()
        evidence_id = str(node.get("evidence_id") or "").strip()
        title = " ".join(
            [p for p in [f"state={state}", f"traceId={trace_id}", f"evidence_id={evidence_id}"] if p.strip()]
        )

        li_classes = ["node", f"state-{_state_class(state)}"]
        if has_children:
            li_classes.append("has-children")
        toggle = "<button class=\"toggle\" type=\"button\" aria-label=\"toggle\"></button>" if has_children else "<span class=\"toggle-spacer\"></span>"
        badge = f"<span class=\"badge state-{_state_class(state)}\">{_escape_html(state)}</span>"
        parts = [
            f"<li class=\"{' '.join(li_classes)}\" data-node-id=\"{_escape_html(task_node_id)}\" data-task-id=\"{_escape_html(task_id)}\" data-state=\"{_escape_html(state)}\" data-notes=\"{_escape_html(notes)}\" title=\"{_escape_html(title)}\">",
            toggle,
            badge,
            f"<span class=\"id\">{_escape_html(task_node_id)}</span>",
        ]
        if task_id:
            parts.append(f"<span class=\"taskid\">{_escape_html(task_id)}</span>")
        if notes:
            parts.append(f"<span class=\"notes\">{_escape_html(notes)}</span>")
        if has_children:
            parts.append("<ul class=\"children\">")
            parts.extend([render_node(child) for child in children])
            parts.append("</ul>")
        parts.append("</li>")
        return "".join(parts)

    html = ["<ul class=\"tree\">"]
    html.extend([render_node(n) for n in nodes])
    html.append("</ul>")
    return "\n".join(html)


def _render_plan_tree_html(
    package_root: Path, *, feature: str, meta: Dict[str, str], enabled_modules: Set[str]
) -> Tuple[str, int]:
    prototype_mode = (meta.get("prototype_mode") or "FRONTEND_AS_PROTOTYPE").strip()
    delivery_intent = (meta.get("delivery_intent") or "FULLSTACK").strip()
    integration_profile = effective_integration_profile(meta)
    plan_topology = effective_plan_topology(meta)
    package_size_mode = effective_package_size_mode(meta)
    phase_raw = (meta.get("phase") or "").strip()
    phase = normalize_phase(phase_raw, default="H") if phase_raw else "H"

    error_count = 0
    sections: List[str] = []
    for module in _enabled_modules_in_order(enabled_modules):
        ledger_rel = _module_ledger_path(module)
        ledger_path = package_root / ledger_rel
        header, rows = _read_ledger_rows_with_header(ledger_path)

        required = {"task_node_id", "task_id", "state", "notes"}
        missing_cols = sorted([c for c in required if c not in {h.strip() for h in header}])
        module_errors: List[str] = []
        if not ledger_path.exists():
            module_errors.append(f"缺少台账文件：{ledger_rel}")
        elif not header:
            module_errors.append(f"台账缺少表头：{ledger_rel}")
        elif missing_cols:
            module_errors.append(f"台账缺少列：{ledger_rel}（missing={', '.join(missing_cols)}）")
        elif not rows:
            module_errors.append(f"台账为空：{ledger_rel}")

        if module_errors:
            error_count += len(module_errors)
            nodes_html = "<div class=\"error\">" + "<br/>".join(_escape_html(e) for e in module_errors) + "</div>"
            total = 0
            done = 0
        else:
            done_states = {"DONE", "SKIPPED"}
            done = sum(1 for r in rows if (r.get("state") or "").strip().upper() in done_states)
            total = len(rows)
            nodes = _build_task_tree(rows, topology=plan_topology)
            nodes_html = _render_task_tree_nodes(nodes)

        title_zh = _module_title_zh(module, prototype_mode=prototype_mode) or module
        header_line = f"{module}（{title_zh}）"
        progress = f"{done}/{total}" if total else "0/0"
        sections.append(
            "\n".join(
                [
                    "<section class=\"module\">",
                    f"<h2>{_escape_html(header_line)}</h2>",
                    f"<div class=\"meta\">ledger: <code>{_escape_html(ledger_rel)}</code> · progress: <code>{_escape_html(progress)}</code></div>",
                    nodes_html,
                    "</section>",
                ]
            )
        )

    generated_at = utc_now_iso()
    html = f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8"/>
  <meta name="viewport" content="width=device-width, initial-scale=1"/>
  <title>Plan Tree（{_escape_html(feature)}）</title>
  <style>
    :root {{
      --bg: #0b1020;
      --panel: #0f172a;
      --text: #e5e7eb;
      --muted: #94a3b8;
      --border: rgba(148,163,184,0.18);
      --match: rgba(250,204,21,0.18);
      --dim: rgba(148,163,184,0.35);
      --todo: #9ca3af;
      --doing: #60a5fa;
      --blocked: #f87171;
      --done: #34d399;
      --skipped: #22c55e;
      --unknown: #a78bfa;
    }}
    body {{
      margin: 0;
      font-family: ui-sans-serif, system-ui, -apple-system, Segoe UI, Roboto, "PingFang SC", "Microsoft YaHei", "Noto Sans CJK SC", Arial, "Apple Color Emoji", "Segoe UI Emoji";
      background: linear-gradient(180deg, var(--bg), #050813);
      color: var(--text);
      height: 100vh;
      display: flex;
      flex-direction: column;
      overflow: hidden;
    }}
    header {{
      position: sticky;
      top: 0;
      z-index: 10;
      backdrop-filter: blur(10px);
      background: rgba(15, 23, 42, 0.72);
      border-bottom: 1px solid var(--border);
      padding: 12px 16px;
    }}
    header .row {{
      display: flex;
      flex-wrap: wrap;
      gap: 10px;
      align-items: center;
      justify-content: space-between;
    }}
    header h1 {{
      font-size: 16px;
      margin: 0;
      font-weight: 650;
    }}
    header .sub {{
      margin-top: 6px;
      font-size: 12px;
      color: var(--muted);
    }}
    .controls {{
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      align-items: center;
    }}
    input[type="search"] {{
      background: rgba(2,6,23,0.55);
      color: var(--text);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 8px 10px;
      min-width: 240px;
      outline: none;
    }}
    button {{
      background: rgba(2,6,23,0.55);
      color: var(--text);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 8px 10px;
      cursor: pointer;
    }}
    button:hover {{ border-color: rgba(148,163,184,0.4); }}
    .controls label {{
      font-size: 12px;
      color: var(--muted);
      display: inline-flex;
      align-items: center;
      gap: 6px;
      padding: 0 6px;
      user-select: none;
    }}
    .controls input[type="checkbox"] {{
      width: 14px;
      height: 14px;
      accent-color: #60a5fa;
    }}
    main {{
      flex: 1 1 auto;
      overflow: hidden;
      padding: 0;
    }}
    .viewport {{
      height: 100%;
      overflow: auto;
      padding: 16px;
    }}
    .viewport.panning {{
      cursor: grab;
      user-select: none;
    }}
    .viewport.dragging {{
      cursor: grabbing;
    }}
    .canvas {{
      max-width: 1200px;
      margin: 0 auto;
    }}
    .legend {{
      display: flex;
      flex-wrap: wrap;
      gap: 8px 12px;
      color: var(--muted);
      font-size: 12px;
      margin: 12px 0 4px;
    }}
    .legend .item {{ display: inline-flex; align-items: center; gap: 6px; }}
    .dot {{
      width: 10px;
      height: 10px;
      border-radius: 999px;
      display: inline-block;
    }}
    .module {{
      background: rgba(15, 23, 42, 0.55);
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 12px 12px 8px;
      margin: 12px 0;
    }}
    .module h2 {{
      font-size: 14px;
      margin: 0 0 6px;
      font-weight: 650;
    }}
    .module .meta {{
      color: var(--muted);
      font-size: 12px;
      margin-bottom: 8px;
    }}
    code {{
      font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", "Courier New", monospace;
      font-size: 12px;
      color: #cbd5e1;
    }}
    .tree {{
      list-style: none;
      margin: 0;
      padding-left: 0;
    }}
    .tree .tree {{
      padding-left: 18px;
      margin-top: 6px;
      border-left: 1px dashed rgba(148,163,184,0.22);
    }}
    .node {{
      position: relative;
      padding: 6px 8px;
      margin: 4px 0;
      border-radius: 10px;
      border: 1px solid rgba(148,163,184,0.14);
      background: rgba(2,6,23,0.35);
      display: flex;
      gap: 8px;
      align-items: center;
      flex-wrap: wrap;
    }}
    .node.match {{ background: var(--match); border-color: rgba(250,204,21,0.45); }}
    .node.dim {{ opacity: 0.35; }}
    .node.hidden {{ display: none; }}
    .toggle {{
      width: 18px;
      height: 18px;
      border-radius: 8px;
      padding: 0;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      border: 1px solid rgba(148,163,184,0.22);
    }}
    .toggle::before {{
      content: "▾";
      font-size: 12px;
      color: var(--muted);
      transform: translateY(-1px);
    }}
    .node.collapsed > .toggle::before {{ content: "▸"; }}
    .toggle-spacer {{
      width: 18px;
      height: 18px;
      display: inline-block;
    }}
    .children {{ margin: 6px 0 0; }}
    .node.collapsed > .children {{ display: none; }}
    .badge {{
      font-size: 11px;
      padding: 3px 8px;
      border-radius: 999px;
      border: 1px solid rgba(148,163,184,0.22);
      color: var(--text);
      letter-spacing: 0.2px;
    }}
    .id {{
      font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", "Courier New", monospace;
      font-size: 12px;
      color: #e2e8f0;
    }}
    .taskid {{
      font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", "Courier New", monospace;
      font-size: 12px;
      color: var(--muted);
    }}
    .notes {{
      font-size: 12px;
      color: var(--text);
    }}
    .error {{
      padding: 10px 12px;
      border-radius: 10px;
      border: 1px solid rgba(248,113,113,0.35);
      background: rgba(248,113,113,0.08);
      color: #fecaca;
      font-size: 12px;
    }}
    .empty {{
      color: var(--muted);
      font-size: 12px;
      padding: 8px 10px;
    }}
    .state-TODO {{ border-left: 3px solid var(--todo); }}
    .state-DOING {{ border-left: 3px solid var(--doing); }}
    .state-BLOCKED {{ border-left: 3px solid var(--blocked); }}
    .state-DONE {{ border-left: 3px solid var(--done); }}
    .state-SKIPPED {{ border-left: 3px solid var(--skipped); }}
    .state-UNKNOWN {{ border-left: 3px solid var(--unknown); }}
    .badge.state-TODO {{ background: rgba(156,163,175,0.10); }}
    .badge.state-DOING {{ background: rgba(96,165,250,0.12); }}
    .badge.state-BLOCKED {{ background: rgba(248,113,113,0.12); }}
    .badge.state-DONE {{ background: rgba(52,211,153,0.10); }}
    .badge.state-SKIPPED {{ background: rgba(34,197,94,0.10); }}
    .badge.state-UNKNOWN {{ background: rgba(167,139,250,0.12); }}
  </style>
</head>
<body>
  <header>
    <div class="row">
      <div>
        <h1>Plan Tree · {_escape_html(feature)}</h1>
        <div class="sub">
          generated_at: <code>{_escape_html(generated_at)}</code> ·
          @phase: <code>{_escape_html(phase)}</code> ·
          @delivery_intent: <code>{_escape_html(delivery_intent)}</code> ·
          @integration_profile: <code>{_escape_html(integration_profile)}</code> ·
          @plan_topology: <code>{_escape_html(plan_topology)}</code> ·
          @package_size_mode: <code>{_escape_html(package_size_mode)}</code>
          {' · <span style="color:#fecaca">errors: <code>%s</code></span>' % error_count if error_count else ''}
        </div>
      </div>
      <div class="controls">
        <input id="search" type="search" placeholder="搜索 task_node_id / task_id / notes" autocomplete="off"/>
        <button id="clearSearch" type="button">清空</button>
        <label><input id="onlyOpen" type="checkbox"/>仅看未完成</label>
        <button id="zoomOut" type="button">-</button>
        <button id="zoomReset" type="button">100%</button>
        <button id="zoomIn" type="button">+</button>
        <label><input id="panMode" type="checkbox"/>拖拽</label>
        <button id="expandAll" type="button">全部展开</button>
        <button id="collapseAll" type="button">全部折叠</button>
      </div>
    </div>
    <div class="legend">
      <span class="item"><span class="dot" style="background:var(--todo)"></span>TODO</span>
      <span class="item"><span class="dot" style="background:var(--doing)"></span>DOING</span>
      <span class="item"><span class="dot" style="background:var(--blocked)"></span>BLOCKED</span>
      <span class="item"><span class="dot" style="background:var(--done)"></span>DONE</span>
      <span class="item"><span class="dot" style="background:var(--skipped)"></span>SKIPPED</span>
    </div>
  </header>
  <main>
    <div id="viewport" class="viewport">
      <div id="canvas" class="canvas">
        {"".join(sections)}
      </div>
    </div>
  </main>
  <script>
    const q = (sel) => document.querySelector(sel);
    const qa = (sel) => Array.from(document.querySelectorAll(sel));

    const viewport = q('#viewport');
    const canvas = q('#canvas');
    const zoomOut = q('#zoomOut');
    const zoomIn = q('#zoomIn');
    const zoomReset = q('#zoomReset');
    const panMode = q('#panMode');

    function clamp(n, min, max) {{ return Math.min(max, Math.max(min, n)); }}

    let zoom = 1;
    const ZOOM_MIN = 0.5;
    const ZOOM_MAX = 2.5;
    const ZOOM_STEP = 0.1;

    function setZoom(next) {{
      if (!viewport || !canvas || !zoomReset) return;
      const prev = zoom;
      zoom = clamp(next, ZOOM_MIN, ZOOM_MAX);
      if (Math.abs(zoom - prev) < 0.0001) return;

      const rect = viewport.getBoundingClientRect();
      const cx = (rect.width / 2) + viewport.scrollLeft;
      const cy = (rect.height / 2) + viewport.scrollTop;
      const ratio = zoom / prev;

      canvas.style.zoom = String(zoom);
      zoomReset.textContent = String(Math.round(zoom * 100)) + '%';

      viewport.scrollLeft = (cx * ratio) - (rect.width / 2);
      viewport.scrollTop = (cy * ratio) - (rect.height / 2);
    }}

    function updatePanMode() {{
      if (!viewport || !panMode) return;
      viewport.classList.toggle('panning', !!panMode.checked);
    }}

    let dragging = false;
    let dragStartX = 0;
    let dragStartY = 0;
    let dragScrollLeft = 0;
    let dragScrollTop = 0;

    function setCollapsed(li, collapsed) {{
      if (!li.classList.contains('has-children')) return;
      li.classList.toggle('collapsed', collapsed);
    }}

    function expandAncestors(li) {{
      let p = li.parentElement;
      while (p) {{
        if (p.tagName === 'LI' && p.classList.contains('has-children')) {{
          setCollapsed(p, false);
        }}
        p = p.parentElement;
      }}
    }}

    function applyOnlyOpen() {{
      const onlyOpen = q('#onlyOpen');
      if (!onlyOpen) return;
      const enabled = !!onlyOpen.checked;
      const queryActive = ((q('#search').value || '').trim() !== '');
      const shouldFilter = enabled && !queryActive;

      const nodes = qa('li.node');
      nodes.forEach(n => n.classList.remove('hidden'));
      if (!shouldFilter) return;

      const doneStates = new Set(['DONE', 'SKIPPED']);
      function keepVisible(li) {{
        const state = (li.dataset.state || '').trim().toUpperCase();
        const children = Array.from(li.querySelectorAll(':scope > ul.children > li.node'));
        let childVisible = false;
        children.forEach(ch => {{ if (keepVisible(ch)) childVisible = true; }});
        const completed = doneStates.has(state);
        const visible = !completed || childVisible;
        li.classList.toggle('hidden', !visible);
        return visible;
      }}

      qa('ul.tree > li.node').forEach(keepVisible);
    }}

    function applySearch() {{
      const query = (q('#search').value || '').trim().toLowerCase();
      const nodes = qa('li.node');
      if (!query) {{
        nodes.forEach(n => {{ n.classList.remove('match'); n.classList.remove('dim'); }});
        return;
      }}
      let matches = 0;
      nodes.forEach(n => {{
        const hay = (n.dataset.nodeId + ' ' + n.dataset.taskId + ' ' + n.dataset.notes).toLowerCase();
        const ok = hay.includes(query);
        n.classList.toggle('match', ok);
        n.classList.toggle('dim', !ok);
        if (ok) {{
          matches += 1;
          expandAncestors(n);
        }}
      }});
      const first = q('li.node.match');
      if (first) {{
        first.scrollIntoView({{ behavior: 'smooth', block: 'center', inline: 'center' }});
      }}
    }}

    function applyView() {{
      applyOnlyOpen();
      applySearch();
    }}

    qa('button.toggle').forEach(btn => {{
      btn.addEventListener('click', (e) => {{
        e.stopPropagation();
        const li = btn.closest('li.node');
        setCollapsed(li, !li.classList.contains('collapsed'));
      }});
    }});

    q('#expandAll').addEventListener('click', () => qa('li.node.has-children').forEach(li => setCollapsed(li, false)));
    q('#collapseAll').addEventListener('click', () => qa('li.node.has-children').forEach(li => setCollapsed(li, true)));
    q('#clearSearch').addEventListener('click', () => {{ q('#search').value=''; applyView(); }});
    q('#search').addEventListener('input', applyView);
    q('#onlyOpen').addEventListener('change', applyView);

    if (zoomOut && zoomIn && zoomReset) {{
      zoomOut.addEventListener('click', () => setZoom(zoom - ZOOM_STEP));
      zoomIn.addEventListener('click', () => setZoom(zoom + ZOOM_STEP));
      zoomReset.addEventListener('click', () => setZoom(1));
    }}
    if (viewport) {{
      viewport.addEventListener('wheel', (e) => {{
        if (!e.ctrlKey) return;
        e.preventDefault();
        const delta = e.deltaY > 0 ? -ZOOM_STEP : ZOOM_STEP;
        setZoom(zoom + delta);
      }}, {{ passive: false }});
    }}

    if (panMode && viewport) {{
      updatePanMode();
      panMode.addEventListener('change', updatePanMode);

      function stopDrag(e) {{
        if (!dragging) return;
        dragging = false;
        viewport.classList.remove('dragging');
        try {{ viewport.releasePointerCapture(e.pointerId); }} catch (err) {{}}
      }}

      viewport.addEventListener('pointerdown', (e) => {{
        if (!panMode.checked) return;
        if (e.button !== 0) return;
        if (e.target.closest('button, input, label, a, select, textarea')) return;
        dragging = true;
        viewport.classList.add('dragging');
        dragStartX = e.clientX;
        dragStartY = e.clientY;
        dragScrollLeft = viewport.scrollLeft;
        dragScrollTop = viewport.scrollTop;
        viewport.setPointerCapture(e.pointerId);
        e.preventDefault();
      }});
      viewport.addEventListener('pointermove', (e) => {{
        if (!dragging) return;
        viewport.scrollLeft = dragScrollLeft - (e.clientX - dragStartX);
        viewport.scrollTop = dragScrollTop - (e.clientY - dragStartY);
      }});
      viewport.addEventListener('pointerup', stopDrag);
      viewport.addEventListener('pointercancel', stopDrag);
    }}
  </script>
</body>
</html>
"""
    return html, error_count


def _confirm_overwrite(*, yes: bool, prompt: str) -> None:
    if yes:
        return
    if not sys.stdin.isatty():
        raise SystemExit("非交互环境下必须提供 `--yes` 才能执行覆写（避免脚本卡死）。")
    answer = input(prompt).strip().lower()
    if answer not in {"y", "yes"}:
        raise SystemExit("已取消覆写。")


def _backup_file(path: Path, *, suffix: str) -> Path:
    backup = path.with_name(path.name + suffix)
    backup.write_bytes(path.read_bytes())
    return backup


def main() -> int:
    configure_utf8_io()
    parser = argparse.ArgumentParser(
        description="刷新 HelloAgents v9 方案包的执行视图（task/ledgers index），并补齐缺失骨架文件"
    )
    parser.add_argument("package", nargs="?", help="方案包目录或方案包名（不传则默认最新）")
    parser.add_argument("--path", default=".", help="项目根目录（默认当前目录）")
    parser.add_argument("--overwrite", action="store_true", help="覆盖缺失骨架之外的模板文件（谨慎）")
    parser.add_argument(
        "--overwrite-integration",
        action="store_true",
        help="仅覆写对接模块 integration/fe-be 的模板文件（用于切换 integration_profile；会生成 .bak.<ts> 备份；谨慎）",
    )
    parser.add_argument("--yes", action="store_true", help="配合覆写参数跳过交互确认（用于 CI/无 TTY）")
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
        enabled_modules = enabled_modules_from_manifest_meta(meta)
    except ValueError as e:
        raise SystemExit(str(e))
    feature = _parse_feature(manifest_text, package_root)

    replacements = {
        "FEATURE": feature,
        "CREATED_AT": meta.get("created_at") or utc_now_iso(),
        "DELIVERY_INTENT": (meta.get("delivery_intent") or "FULLSTACK").strip(),
        "PROTOTYPE_MODE": (meta.get("prototype_mode") or "FRONTEND_AS_PROTOTYPE").strip(),
        "FRONTEND_STACK": (meta.get("frontend_stack") or "UNKNOWN").strip(),
        "BACKEND_STACK": (meta.get("backend_stack") or "UNKNOWN").strip(),
        "EXECUTION_MASTER": (meta.get("execution_master") or "LEDGER_MASTER").strip(),
        "SSOT_VERSION": (meta.get("ssot_version") or "1").strip(),
        "ENABLED_TASK_MODULES": (meta.get("enabled_task_modules") or "auto").strip(),
    }
    try:
        replacements["PACKAGE_PREFIX"] = str(package_root.relative_to(project_root)).replace("\\", "/")
    except Exception:
        replacements["PACKAGE_PREFIX"] = f"helloagents/plan/{package_root.name}"
    replacements.update(
        skill_bindings_placeholders(replacements["FRONTEND_STACK"], replacements["BACKEND_STACK"])
    )

    integration_profile = effective_integration_profile(meta)
    plan_topology = effective_plan_topology(meta)
    overwrite_integration = bool(getattr(args, "overwrite_integration", False))
    integration_overwrite_paths = {
        "tracks/integration/fe-be-contract.md",
        "outputs/integration/fe-be-handoff.md",
        "ledgers/integration/fe-be/ledger.csv",
        "outputs/tasks/integration/fe-be-task.md",
    }

    if overwrite_integration and "integration/fe-be" not in enabled_modules:
        raise SystemExit("`--overwrite-integration` 仅在已启用模块 `integration/fe-be` 时可用。")

    overwrite_suffix = f".bak.{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"
    if overwrite_integration:
        will_overwrite = sorted(
            [p for p in integration_overwrite_paths if (package_root / p).exists()],
            key=lambda s: s,
        )
        if will_overwrite:
            print("[!] overwrite-integration 将覆写以下文件（并生成同目录 .bak.<timestamp> 备份）：", file=sys.stderr)
            for rel in will_overwrite:
                print(f"  - {rel}", file=sys.stderr)
            _confirm_overwrite(
                yes=bool(args.yes),
                prompt="确认覆写 integration/fe-be 模块文件？输入 yes 继续：",
            )

    created: List[str] = []
    overwritten: List[str] = []
    for rel_path, template_name in _files_to_templates_for_modules(
        enabled_modules, integration_profile=integration_profile
    ).items():
        target = package_root / rel_path
        before = target.exists()
        rendered = _render_from_template(template_name, replacements)
        should_overwrite = bool(args.overwrite) or (overwrite_integration and rel_path in integration_overwrite_paths)
        if should_overwrite and before:
            overwritten.append(rel_path)
        if overwrite_integration and rel_path in integration_overwrite_paths and before and not args.overwrite:
            backup_path = _backup_file(target, suffix=overwrite_suffix)
            try:
                rel_backup = str(backup_path.relative_to(package_root)).replace("\\", "/")
            except Exception:
                rel_backup = str(backup_path).replace("\\", "/")
            print(f"[~] backup: {rel_path} -> {rel_backup}", file=sys.stderr)
        write_text(target, rendered, overwrite=should_overwrite)
        if not before and target.exists():
            created.append(rel_path)

    # outputs/task.md
    task_path = package_root / "outputs" / "task.md"
    task_md = read_text(task_path) if task_path.exists() else f"# Task（{feature}）\n"
    task_body = _generate_task_auto_block(package_root, feature, meta, enabled_modules)
    new_task_md, task_changed = _upsert_auto_block(task_md, task_body)
    write_text(task_path, new_task_md, overwrite=True)

    # ledgers/index.md
    ledgers_index_path = package_root / "ledgers" / "index.md"
    ledgers_index_md = (
        read_text(ledgers_index_path) if ledgers_index_path.exists() else f"# Ledgers Index（{feature}）\n"
    )
    ledgers_body = _generate_ledgers_index_auto_block(package_root, feature, meta, enabled_modules)
    new_ledgers_index_md, ledgers_changed = _upsert_auto_block(ledgers_index_md, ledgers_body)
    write_text(ledgers_index_path, new_ledgers_index_md, overwrite=True)

    if created:
        print("[+] created:")
        for rel in created:
            print(f"  - {rel}")
    if overwrite_integration and overwritten:
        print("[~] overwritten (integration):", file=sys.stderr)
        for rel in sorted([p for p in overwritten if p in integration_overwrite_paths]):
            print(f"  - {rel}", file=sys.stderr)
    if task_changed:
        print("[~] updated: outputs/task.md")
    if ledgers_changed:
        print("[~] updated: ledgers/index.md")

    updated_skill_bindings = _sync_skill_bindings_in_package(package_root, replacements)
    if updated_skill_bindings:
        print(f"[~] updated: skill-bindings ({len(updated_skill_bindings)} files)")

    updated_slices = _sync_task_slices_from_ledgers(package_root, enabled_modules, plan_topology=plan_topology)
    if updated_slices:
        print(f"[~] updated: task-slices ({len(updated_slices)} files)")

    ctx_written = _sync_task_context_packs(
        package_root=package_root,
        project_root=project_root,
        feature=feature,
        meta=meta,
        enabled_modules=enabled_modules,
    )
    if ctx_written:
        print(f"[~] updated: task-context ({ctx_written} files)")

    plan_tree_html, plan_tree_errors = _render_plan_tree_mindmap_html(
        package_root,
        project_root=project_root,
        feature=feature,
        meta=meta,
        enabled_modules=enabled_modules,
    )
    write_text(package_root / "outputs" / "plan-tree.html", plan_tree_html, overwrite=True)
    print("[~] updated: outputs/plan-tree.html")
    if plan_tree_errors:
        print(f"[!] plan-tree: {plan_tree_errors} issues detected（详见 outputs/plan-tree.html）", file=sys.stderr)
    print(str(package_root).replace("\\", "/"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
