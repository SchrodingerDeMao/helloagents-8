#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from __future__ import annotations

import argparse
import csv
import hashlib
import re
import sys
from pathlib import Path
from typing import Dict, List, Sequence, Set, Tuple

sys.dont_write_bytecode = True

from utils import (
    configure_utf8_io,
    enabled_modules_from_manifest_meta,
    effective_integration_profile,
    effective_plan_topology,
    parse_manifest_meta,
    read_text,
    resolve_package_path,
    to_rel_posix,
)


RESERVED_META_PATHS = {
    "manifest.md",
    "outputs/task.md",
    "tracks/acceptance/release-gate.md",
    "ledgers/index.md",
}

REQUIRED_LEDGER_COLUMNS = {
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

WRITE_SCOPE_PLACEHOLDERS = {"", "[?]", "TBD"}
DEPENDS_ON_PLACEHOLDERS = {"", "[?]", "TBD", "NONE"}
WRITE_SCOPE_SPLIT_RE = re.compile(r"\|")
WRITE_SCOPE_INVALID_CHARS_RE = re.compile(r"[\*\?\[\]\{\}\(\)]")

ALLOWED_TASK_STATES = {"TODO", "DOING", "DONE", "BLOCKED", "SKIPPED"}
TERMINAL_TASK_STATES = {"DONE", "SKIPPED"}

MINREQ_CONTRACT_BEGIN = "<!-- HA_MINREQ:BEGIN contract_matrix:v1 -->"
MINREQ_CONTRACT_END = "<!-- HA_MINREQ:END contract_matrix:v1 -->"
MINREQ_HANDOFF_BEGIN = "<!-- HA_MINREQ:BEGIN handoff_checklist:v1 -->"
MINREQ_HANDOFF_END = "<!-- HA_MINREQ:END handoff_checklist:v1 -->"
MINREQ_PLACEHOLDERS = ("[待补充]", "[?]", "TBD")

FROZEN_CONTRACT_FORBIDDEN_TOKENS = ("TODO", *MINREQ_PLACEHOLDERS)
FROZEN_CONTRACT_PARALLEL_READY_TRUE_RE = re.compile(r"(?im)\bparallel_ready\s*=\s*TRUE\b")

SSOT_AUTO_DRAFT_MARKER = "<!-- HA_AUTO_DRAFT:BEGIN"

PACKAGE_KIND_META_KEY = "package_kind"
PACKAGE_KIND_MAIN = "MAIN"
PACKAGE_KIND_CHILD = "CHILD"
CHILD_REF_PREFIX = "ha_child_package:v1="
PARENT_REF_BEGIN = "<!-- HA_PARENT_REF:BEGIN v1 -->"
PARENT_REF_END = "<!-- HA_PARENT_REF:END v1 -->"
CHILD_PARENT_META_KEYS = (
    "parent_package",
    "parent_task_node_id",
    "parent_ledger_id",
)
CHILD_FREEZE_META_KEYS = (
    "parent_freeze_at",
    "parent_freeze_sha256",
)
PARENT_PLACEHOLDERS = {"", "NONE", "[?]", "[待补充]", "TBD"}
SSOT_REL_PATHS = (
    "tracks/product/requirement-source.md",
    "tracks/product/prd.md",
    "tracks/data/schema-baseline.md",
    "tracks/data/interaction-model.md",
)

SSOT_CLARIFIED_FORBIDDEN_TOKENS = (
    "[?]",
    "TBD",
    "[待补充]",
    "[一句话需求描述]",
    "UNRESOLVED:",
    "CONFIRM:",
)
SSOT_CLARIFIED_MUSTACHE_RE = re.compile(r"\{\{[^}]+\}\}")
SSOT_CLARIFIED_UNCHECKED_RE = re.compile(r"^\s*[-*]\s*\[\s*\]\s+")

QUALITY_GATE_RELEASE_GATE_MARKERS = [
    "## 1. Pre-mortem",
    "## 2. DoD",
    "## 3. 契约/追溯矩阵",
    "## 4. 跨角色 UAT",
    "## 5. Release Gate",
    "## 6. Blameless Postmortem",
]

QUALITY_GATE_ACCEPTANCE_LEDGER_IDS = [
    "test/frontend-acceptance",
    "test/backend-acceptance",
    "test/integration-acceptance",
]

SCHEMA_MIGRATION_SQL_REL_PATH = "tracks/data/schema-migration.sql"
SCHEMA_DDL_KEYWORDS = (
    "alter table",
    "create table",
    "add column",
    "modify column",
    "drop column",
    "create index",
    "drop index",
)
SCHEMA_NO_CHANGE_MARKER = "NO_SCHEMA_CHANGE=YES"
SCHEMA_NO_CHANGE_LINE_RE = re.compile(r"(?im)^\s*(?:--\s*)?NO_SCHEMA_CHANGE\s*=\s*YES\s*;?\s*$")
SCHEMA_TRUTH_SOURCE_META_KEY = "schema_truth_source"
SCHEMA_TRUTH_SOURCE_DISABLED_VALUES = {"NONE", "SKIP"}
SCHEMA_TRUTH_SOURCE_AUTO_VALUES = {"", "AUTO"}
SCHEMA_TRUTH_SOURCE_FILENAME_HINTS = ("schema", "ddl", "database", "init")
SCHEMA_TRUTH_SOURCE_EXACT_FILENAMES = {"db_schema.sql", "schema.sql", "database.sql", "ddl.sql", "init.sql"}
SCHEMA_TRUTH_SOURCE_EXCLUDE_DIRS = {
    ".git",
    ".idea",
    ".vscode",
    "node_modules",
    "target",
    "dist",
    "build",
    "out",
    "vendor",
    "venv",
    ".venv",
    "__pycache__",
    "helloagents",
}

KB_SYNC_MODE_META_KEY = "kb_sync_mode"
KB_SYNC_MODE_AUTO_VALUES = {"", "AUTO"}
KB_SYNC_MODE_DISABLED_VALUES = {"NONE", "SKIP"}

KB_SYNC_DOMAIN_META_KEYS = {
    "backend": "kb_sync_backend_paths",
    "frontend": "kb_sync_frontend_paths",
    "integration": "kb_sync_integration_paths",
    "test": "kb_sync_test_paths",
    "data": "kb_sync_data_paths",
}

MODULE_TO_KB_DOMAINS = {
    "backend/implementation": {"backend"},
    "frontend/static": {"frontend"},
    "ui/prototype": {"frontend"},
    "ui/frontend-prototype": {"frontend"},
    "integration/contract-freeze": {"integration", "backend", "frontend"},
    "integration/fe-be": {"integration", "backend", "frontend"},
    "test/frontend-acceptance": {"test", "frontend"},
    "test/backend-acceptance": {"test", "backend"},
    "test/integration-acceptance": {"test", "integration", "backend", "frontend"},
    "data/schema-baseline": {"data", "backend"},
    "data/interaction-model": {"data", "backend"},
}

KB_DOMAIN_AUTO_CORE_PATHS = {
    "backend": [
        "helloagents/wiki/api.md",
        "helloagents/wiki/data.md",
        "helloagents/wiki/modules/backend.md",
        "helloagents/wiki/modules/server.md",
    ],
    "frontend": [
        # 前端域不写死具体模块文件名，优先走 modules 关键词自动发现。
        "helloagents/wiki/overview.md",
    ],
    "integration": [
        "helloagents/wiki/api.md",
        "helloagents/wiki/arch.md",
        "helloagents/wiki/overview.md",
    ],
    "test": [
        "helloagents/wiki/memories/index.md",
        "helloagents/wiki/overview.md",
    ],
    "data": [
        "helloagents/wiki/data.md",
        "helloagents/wiki/api.md",
    ],
}

KB_DOMAIN_MODULE_FILENAME_KEYWORDS = {
    "backend": ("backend", "server", "erp", "infra", "system", "api"),
    "frontend": ("frontend", "front", "web", "ui", "uniapp", "admin"),
    "integration": ("integration", "contract", "handoff"),
    "test": ("test", "acceptance", "uat", "regression"),
    "data": ("data", "schema", "database", "ddl"),
}

KB_PATH_VALUE_SPLIT_RE = re.compile(r"[|,]")

HA_REQ_LIST_BEGIN = "<!-- HA_REQ_LIST:BEGIN -->"
HA_REQ_LIST_END = "<!-- HA_REQ_LIST:END -->"
REQ_LIST_LINE_RE = re.compile(r"^\s*-\s*(?P<id>REQ-(?P<num>\d+))\b\s*:", re.IGNORECASE)
REQ_TOKEN_RE = re.compile(r"^REQ-(?P<num>\d+)$", re.IGNORECASE)


def _error(msg: str) -> str:
    return f"[X] {msg}"


def _warn(msg: str) -> str:
    return f"[!] {msg}"


def _ok(msg: str) -> str:
    return f"[√] {msg}"


def _is_placeholder(value: str) -> bool:
    return (value or "").strip() in WRITE_SCOPE_PLACEHOLDERS


def _has_freeze_anchor_ref(value: str) -> bool:
    v = (value or "").strip()
    if _is_placeholder(v):
        return False
    parts = [p.strip() for p in KB_PATH_VALUE_SPLIT_RE.split(v)]
    for part in parts:
        if not part or _is_placeholder(part):
            continue
        if "#" not in part:
            continue
        before, anchor = part.split("#", 1)
        if before.strip() and anchor.strip():
            return True
    return False


def _split_write_scope(value: str) -> List[str]:
    parts = [p.strip() for p in WRITE_SCOPE_SPLIT_RE.split(value or "")]
    return [p for p in parts if p]


def _validate_write_scope_syntax(value: str, *, project_root: Path) -> List[str]:
    v = (value or "").strip()
    if _is_placeholder(v):
        return []
    if v.startswith("|") or v.endswith("|") or "||" in v:
        return ["write_scope 不允许出现空项（|| 或首尾 |）"]
    items = _split_write_scope(v)
    if not items:
        return ["write_scope 为空"]
    errors: List[str] = []
    for item in items:
        if ".." in item:
            errors.append("write_scope 不允许包含 ..")
        if "\\" in item:
            errors.append("write_scope 不允许包含反斜杠 \\")
        if re.match(r"^[a-zA-Z]:/", item) or item.startswith("/"):
            errors.append("write_scope 不允许使用绝对路径")
        if WRITE_SCOPE_INVALID_CHARS_RE.search(item):
            errors.append("write_scope 不允许包含 glob/正则元字符（* ? [ ] { } ( )）")

        stripped = item.rstrip("/")
        if not stripped:
            errors.append("write_scope 路径项非法：不允许使用根目录 `/`")
            continue
        p = project_root / stripped
        if not p.exists():
            continue
        if p.is_dir() and not item.endswith("/"):
            errors.append(f"write_scope 目录项必须以 / 结尾：{item}")
        if p.is_file() and item.endswith("/"):
            errors.append(f"write_scope 文件项不得以 / 结尾：{item}")
    return errors


def _scope_overlap(a: str, b: str) -> bool:
    if a == b:
        return True
    a_is_dir = a.endswith("/")
    b_is_dir = b.endswith("/")
    if a_is_dir and b.startswith(a):
        return True
    if b_is_dir and a.startswith(b):
        return True
    if a_is_dir and b_is_dir and (a.startswith(b) or b.startswith(a)):
        return True
    return False


def _validate_write_scope_mutex(scopes: Dict[str, List[str]]) -> List[str]:
    errors: List[str] = []
    ledger_ids = sorted(scopes.keys())
    for i in range(len(ledger_ids)):
        for j in range(i + 1, len(ledger_ids)):
            a_id = ledger_ids[i]
            b_id = ledger_ids[j]
            for a in scopes[a_id]:
                for b in scopes[b_id]:
                    if _scope_overlap(a, b):
                        errors.append(f"write_scope 冲突：`{a_id}` 与 `{b_id}`（{a} <-> {b}）")
    return errors


def _read_ledger_write_scope(ledger_path: Path, label: str) -> Tuple[str, str, List[str], List[str]]:
    errors: List[str] = []
    warnings: List[str] = []
    with ledger_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        fieldnames = [n.strip() for n in (reader.fieldnames or []) if n]
        if not fieldnames:
            return "", "", [_error(f"空台账或缺少表头：{label}")], []

        missing_cols = sorted(REQUIRED_LEDGER_COLUMNS - set(fieldnames))
        if missing_cols:
            cols = ", ".join(missing_cols)
            return "", "", [_error(f"缺少列：{cols}（{label}）")], []

        write_scopes: Set[str] = set()
        ledger_ids: Set[str] = set()
        lanes: Set[str] = set()
        task_node_ids: Set[str] = set()
        task_ids: Set[str] = set()
        for row in reader:
            task_node_id = (row.get("task_node_id") or "").strip()
            if not task_node_id:
                errors.append(_error(f"task_node_id 为空：{label}"))
            elif _is_placeholder(task_node_id):
                errors.append(_error(f"task_node_id 仍为占位符：{label}"))
            elif task_node_id in task_node_ids:
                errors.append(_error(f"task_node_id 重复：{label}（{task_node_id}）"))
            else:
                task_node_ids.add(task_node_id)

            task_id = (row.get("task_id") or "").strip()
            if not task_id:
                errors.append(_error(f"task_id 为空：{label}"))
            elif _is_placeholder(task_id):
                errors.append(_error(f"task_id 仍为占位符：{label}"))
            elif task_id in task_ids:
                errors.append(_error(f"task_id 重复：{label}（{task_id}）"))
            else:
                task_ids.add(task_id)

            state = (row.get("state") or "").strip()
            if not state:
                errors.append(_error(f"state 为空：{label}"))
            elif state not in ALLOWED_TASK_STATES:
                allowed = ", ".join(sorted(ALLOWED_TASK_STATES))
                errors.append(_error(f"state 非法：{label}（{state}；allowed={allowed}）"))

            ws = (row.get("write_scope") or "").strip()
            if ws:
                write_scopes.add(ws)
            lid = (row.get("ledger_id") or "").strip()
            if lid:
                ledger_ids.add(lid)
            lane = (row.get("lane") or "").strip()
            if lane:
                lanes.add(lane)

        if not write_scopes:
            return "", "", [_error(f"write_scope 为空：{ledger_path.name}")], warnings

        non_placeholder = {ws for ws in write_scopes if not _is_placeholder(ws)}
        if len(non_placeholder) > 1:
            errors.append(_error(f"同一 ledger 内 write_scope 不一致：{label}"))

        if len(ledger_ids) > 1:
            errors.append(_error(f"同一 ledger 内 ledger_id 不一致：{label}"))
        if len(lanes) > 1:
            errors.append(_error(f"同一 ledger 内 lane 不一致：{label}"))

        ledger_id = next(iter(ledger_ids), "")
        lane = next(iter(lanes), "")
        value = next(iter(non_placeholder), next(iter(write_scopes)))
        return (
            ledger_id,
            lane,
            errors,
            warnings + [_warn(f"write_scope 未填写（占位符）：{label}")] if _is_placeholder(value) else warnings,
        )


def _expected_files_for_modules(enabled_modules: Set[str]) -> List[str]:
    files: List[str] = [
        "manifest.md",
        "tracks/product/requirement-source.md",
        "tracks/product/prd.md",
        "tracks/product/business-flow.mmd",
        "tracks/ux/interaction-flow.mmd",
        "tracks/data/schema-baseline.md",
        SCHEMA_MIGRATION_SQL_REL_PATH,
        "tracks/data/interaction-model.md",
        "tracks/acceptance/release-gate.md",
        "outputs/why.md",
        "outputs/how.md",
        "outputs/task.md",
        "ledgers/index.md",
        "ledgers/data/schema-baseline/ledger.csv",
        "ledgers/data/interaction-model/ledger.csv",
        "outputs/tasks/data/schema-baseline-task.md",
        "outputs/tasks/data/interaction-model-task.md",
    ]

    if "backend/implementation" in enabled_modules:
        files += [
            "tracks/backend/api-spec.md",
            "ledgers/backend/implementation/ledger.csv",
            "outputs/tasks/backend/implementation-task.md",
        ]
    if "frontend/static" in enabled_modules:
        files += [
            "tracks/frontend/implementation-and-interaction.md",
            "ledgers/frontend/static/ledger.csv",
            "outputs/tasks/frontend/static-task.md",
        ]
    if "ui/prototype" in enabled_modules:
        files += [
            "tracks/ui/prototype-spec.md",
            "tracks/ui/prototype-delivery.md",
            "ledgers/ui/prototype/ledger.csv",
            "outputs/tasks/ui/prototype-task.md",
        ]
    if "ui/frontend-prototype" in enabled_modules:
        files += [
            "tracks/ui/prototype-spec.md",
            "tracks/ui/prototype-delivery.md",
            "ledgers/ui/frontend-prototype/ledger.csv",
            "outputs/tasks/ui/frontend-prototype-task.md",
        ]
    if "integration/contract-freeze" in enabled_modules:
        files += [
            "tracks/integration/fe-be-contract.md",
            "outputs/integration/fe-be-handoff.md",
            "ledgers/integration/contract-freeze/ledger.csv",
            "outputs/tasks/integration/contract-freeze-task.md",
        ]
    if "integration/fe-be" in enabled_modules:
        files += [
            "tracks/integration/fe-be-contract.md",
            "outputs/integration/fe-be-handoff.md",
            "ledgers/integration/fe-be/ledger.csv",
            "outputs/tasks/integration/fe-be-task.md",
        ]
    if "test/frontend-acceptance" in enabled_modules:
        files += [
            "tracks/test/test-cases.md",
            "tracks/test/test-procedure.md",
            "ledgers/test/frontend-acceptance/ledger.csv",
            "outputs/tasks/test/frontend-acceptance-task.md",
        ]
    if "test/backend-acceptance" in enabled_modules:
        files += [
            "tracks/test/test-cases.md",
            "tracks/test/test-procedure.md",
            "ledgers/test/backend-acceptance/ledger.csv",
            "outputs/tasks/test/backend-acceptance-task.md",
        ]
    if "test/integration-acceptance" in enabled_modules:
        files += [
            "tracks/test/test-cases.md",
            "tracks/test/test-procedure.md",
            "ledgers/test/integration-acceptance/ledger.csv",
            "outputs/tasks/test/integration-acceptance-task.md",
        ]

    if "meta/final-review" in enabled_modules:
        files += [
            "ledgers/meta/final-review/ledger.csv",
            "outputs/tasks/meta/final-review-task.md",
        ]

    return files


def _extract_marked_block(text: str, begin: str, end: str) -> str | None:
    try:
        b = text.index(begin)
        e = text.index(end, b + len(begin))
    except ValueError:
        return None
    return text[b + len(begin) : e]


def _validate_minimal_required_integration(
    package_root: Path,
    *,
    meta: Dict[str, str],
    enabled_modules: Set[str],
    require_executable: bool,
    require_finalized: bool,
) -> Tuple[List[str], List[str]]:
    errors: List[str] = []
    warnings: List[str] = []
    if "integration/fe-be" not in enabled_modules:
        return errors, warnings

    try:
        integration_profile = effective_integration_profile(meta)
    except ValueError as e:
        errors.append(_error(str(e)))
        return errors, warnings

    if integration_profile != "MINIMAL_REQUIRED":
        return errors, warnings

    contract_path = package_root / "tracks" / "integration" / "fe-be-contract.md"
    handoff_path = package_root / "outputs" / "integration" / "fe-be-handoff.md"
    contract_text = read_text(contract_path)
    handoff_text = read_text(handoff_path)

    contract_block = _extract_marked_block(contract_text, MINREQ_CONTRACT_BEGIN, MINREQ_CONTRACT_END)
    handoff_block = _extract_marked_block(handoff_text, MINREQ_HANDOFF_BEGIN, MINREQ_HANDOFF_END)

    def add(msg: str) -> None:
        if require_executable or require_finalized:
            errors.append(_error(msg))
        else:
            warnings.append(_warn(msg))

    if contract_block is None:
        add(
            "MINIMAL_REQUIRED：缺少 contract_matrix 锚点块："
            + to_rel_posix(contract_path.relative_to(package_root))
        )
    if handoff_block is None:
        add(
            "MINIMAL_REQUIRED：缺少 handoff_checklist 锚点块："
            + to_rel_posix(handoff_path.relative_to(package_root))
        )

    if require_finalized:
        if contract_block is not None and any(p in contract_block for p in MINREQ_PLACEHOLDERS):
            errors.append(
                _error("MINIMAL_REQUIRED：contract_matrix 仍包含占位符（请补齐并移除 `[待补充]`/`[?]`/`TBD`）")
            )
        if handoff_block is not None and any(p in handoff_block for p in MINREQ_PLACEHOLDERS):
            errors.append(
                _error("MINIMAL_REQUIRED：handoff_checklist 仍包含占位符（请补齐并移除 `[待补充]`/`[?]`/`TBD`）")
            )

    return errors, warnings


def _validate_ssot_dependency(package_root: Path) -> List[str]:
    errors: List[str] = []
    prd = read_text(package_root / "tracks/product/prd.md")
    schema = read_text(package_root / "tracks/data/schema-baseline.md")
    model = read_text(package_root / "tracks/data/interaction-model.md")

    if "tracks/product/requirement-source.md" not in prd:
        errors.append(_error("`tracks/product/prd.md` 必须引用 `tracks/product/requirement-source.md`"))
    if "tracks/product/requirement-source.md" not in schema or "tracks/product/prd.md" not in schema:
        errors.append(_error("`tracks/data/schema-baseline.md` 必须引用 requirement-source + prd"))
    if "tracks/product/requirement-source.md" not in model or "tracks/data/schema-baseline.md" not in model:
        errors.append(_error("`tracks/data/interaction-model.md` 必须引用 requirement-source + schema-baseline"))
    return errors


def _validate_ssot_auto_draft_removed(package_root: Path) -> List[str]:
    errors: List[str] = []
    ssot_paths = [
        "tracks/data/schema-baseline.md",
        "tracks/data/interaction-model.md",
    ]
    for rel in ssot_paths:
        text = read_text(package_root / rel)
        if SSOT_AUTO_DRAFT_MARKER in text:
            errors.append(
                _error(
                    f"SSOT 门禁：`{rel}` 仍包含 HA_AUTO_DRAFT 自动草稿区块；请人工确认后删除该区块再通过 `--require-finalized`。"
                )
            )
    return errors


def _ssot_snippet(line: str) -> str:
    token = (line or "").strip().replace("\t", " ")
    if len(token) <= 160:
        return token
    return token[:160] + "…"


def _validate_ssot_clarified(package_root: Path) -> List[str]:
    errors: List[str] = []
    for rel in SSOT_REL_PATHS:
        path = package_root / rel
        try:
            text = read_text(path)
        except Exception as exc:  # noqa: BLE001
            errors.append(_error(f"SSOT 澄清门禁：读取失败：{rel}（{exc}）"))
            continue
        for idx, line in enumerate((text or "").splitlines(), start=1):
            if SSOT_CLARIFIED_UNCHECKED_RE.search(line or ""):
                errors.append(_error(f"SSOT 澄清门禁：{rel}:{idx} kind=unchecked_task snippet={_ssot_snippet(line)}"))
            if SSOT_CLARIFIED_MUSTACHE_RE.search(line or ""):
                errors.append(_error(f"SSOT 澄清门禁：{rel}:{idx} kind=mustache snippet={_ssot_snippet(line)}"))
            for token in SSOT_CLARIFIED_FORBIDDEN_TOKENS:
                if token and token in (line or ""):
                    errors.append(
                        _error(
                            f"SSOT 澄清门禁：{rel}:{idx} kind=forbidden_token token={token} snippet={_ssot_snippet(line)}"
                        )
                    )
    return errors


def _validate_consumer_references(package_root: Path, enabled_modules: Set[str]) -> List[str]:
    errors: List[str] = []
    ssot_refs = [
        "tracks/product/requirement-source.md",
        "tracks/data/schema-baseline.md",
        "tracks/data/interaction-model.md",
    ]

    if "backend/implementation" in enabled_modules:
        text = read_text(package_root / "tracks/backend/api-spec.md")
        if not all(r in text for r in ssot_refs):
            errors.append(_error("`tracks/backend/api-spec.md` 必须引用 requirement-source + schema-baseline + interaction-model"))

    if "frontend/static" in enabled_modules:
        text = read_text(package_root / "tracks/frontend/implementation-and-interaction.md")
        if not all(r in text for r in ssot_refs):
            errors.append(
                _error("`tracks/frontend/implementation-and-interaction.md` 必须引用 requirement-source + schema-baseline + interaction-model")
            )

    if {"ui/prototype", "ui/frontend-prototype"} & enabled_modules:
        text = read_text(package_root / "tracks/ui/prototype-spec.md")
        if not all(r in text for r in ssot_refs):
            errors.append(_error("`tracks/ui/prototype-spec.md` 必须引用 requirement-source + schema-baseline + interaction-model"))

    if "integration/fe-be" in enabled_modules:
        text = read_text(package_root / "tracks/integration/fe-be-contract.md")
        if "tracks/backend/api-spec.md" not in text:
            errors.append(_error("`tracks/integration/fe-be-contract.md` 必须引用 `tracks/backend/api-spec.md`"))

    return errors


def _extract_incremental_schema_tokens(schema_baseline_text: str) -> Set[str]:
    lines = (schema_baseline_text or "").splitlines()
    in_incremental_section = False
    tokens: Set[str] = set()

    for line in lines:
        stripped = line.strip()
        if stripped.startswith("## "):
            if "增量设计" in stripped:
                in_incremental_section = True
                continue
            if in_incremental_section:
                break
        if not in_incremental_section:
            continue

        for token in re.findall(r"`([a-z][a-z0-9_]*)`", stripped):
            if "_" not in token:
                continue
            tokens.add(token)
    return tokens


def _validate_schema_migration_gate(package_root: Path) -> List[str]:
    errors: List[str] = []
    schema_baseline_path = package_root / "tracks/data/schema-baseline.md"
    migration_sql_path = package_root / SCHEMA_MIGRATION_SQL_REL_PATH

    if not schema_baseline_path.exists():
        return errors
    if not migration_sql_path.exists():
        errors.append(_error(f"缺少文件：{SCHEMA_MIGRATION_SQL_REL_PATH}"))
        return errors

    schema_baseline_text = read_text(schema_baseline_path)
    migration_sql_text = read_text(migration_sql_path)
    declared_tokens = sorted(_extract_incremental_schema_tokens(schema_baseline_text))
    migration_sql_text_lower = migration_sql_text.lower()

    if declared_tokens:
        has_ddl = any(keyword in migration_sql_text_lower for keyword in SCHEMA_DDL_KEYWORDS)
        if not has_ddl:
            errors.append(
                _error(
                    f"Schema 门禁：`{SCHEMA_MIGRATION_SQL_REL_PATH}` 未检测到 DDL 语句（expected one of: {', '.join(SCHEMA_DDL_KEYWORDS)}）"
                )
            )
        missing = [
            token
            for token in declared_tokens
            if re.search(rf"\b{re.escape(token)}\b", migration_sql_text, flags=re.IGNORECASE) is None
        ]
        if missing:
            errors.append(
                _error(
                    f"Schema 门禁：`tracks/data/schema-baseline.md` 声明了增量字段，但 `{SCHEMA_MIGRATION_SQL_REL_PATH}` 未覆盖：{', '.join(missing)}"
                )
            )
        return errors

    if SCHEMA_NO_CHANGE_LINE_RE.search(migration_sql_text) is None:
        errors.append(
            _error(
                f"Schema 门禁：未检测到增量字段声明时，`{SCHEMA_MIGRATION_SQL_REL_PATH}` 需显式标记 `{SCHEMA_NO_CHANGE_MARKER}`"
            )
        )
    return errors


def _iter_auto_schema_truth_source_candidates(project_root: Path) -> List[Path]:
    candidates: List[Path] = []
    for sql_path in project_root.rglob("*.sql"):
        try:
            rel = sql_path.relative_to(project_root)
        except Exception:
            continue
        rel_parts = [p.lower() for p in rel.parts]
        if any(part in SCHEMA_TRUTH_SOURCE_EXCLUDE_DIRS for part in rel_parts[:-1]):
            continue

        filename = sql_path.name.lower()
        if filename in SCHEMA_TRUTH_SOURCE_EXACT_FILENAMES or any(
            hint in filename for hint in SCHEMA_TRUTH_SOURCE_FILENAME_HINTS
        ):
            candidates.append(sql_path)

    return candidates


def _pick_best_auto_schema_truth_source(project_root: Path, declared_tokens: Sequence[str]) -> Path | None:
    candidates = _iter_auto_schema_truth_source_candidates(project_root)
    if not candidates:
        return None

    scored: List[Tuple[int, int, int, Path]] = []
    for path in candidates:
        text = read_text(path)
        token_hits = 0
        for token in declared_tokens:
            if re.search(rf"\b{re.escape(token)}\b", text, flags=re.IGNORECASE):
                token_hits += 1

        rel_lower = to_rel_posix(path.relative_to(project_root)).lower()
        filename_lower = path.name.lower()
        score = 0
        if filename_lower == "db_schema.sql":
            score += 100
        if "/mysql/" in rel_lower or rel_lower.startswith("mysql/"):
            score += 30
        if "/sql/" in rel_lower or rel_lower.startswith("sql/"):
            score += 20
        if filename_lower in SCHEMA_TRUTH_SOURCE_EXACT_FILENAMES:
            score += 10

        # 排序：优先 token 命中数，其次路径评分，最后较短路径优先
        scored.append((token_hits, score, -len(rel_lower), path))

    scored.sort(reverse=True)
    best_hits, _best_score, _neg_len, best_path = scored[0]
    if best_hits <= 0:
        return None
    return best_path


def _resolve_project_schema_truth_source(
    project_root: Path, meta: Dict[str, str], declared_tokens: Sequence[str]
) -> Tuple[Path | None, List[str]]:
    errors: List[str] = []
    configured = (meta.get(SCHEMA_TRUTH_SOURCE_META_KEY) or "").strip()
    configured_upper = configured.upper()
    if configured_upper in SCHEMA_TRUTH_SOURCE_DISABLED_VALUES:
        return None, errors
    if configured_upper in SCHEMA_TRUTH_SOURCE_AUTO_VALUES:
        return _pick_best_auto_schema_truth_source(project_root, declared_tokens), errors

    normalized = configured.replace("\\", "/")
    if normalized.startswith("/") or re.match(r"^[a-zA-Z]:/", normalized):
        errors.append(
            _error(f"Schema 门禁：`@{SCHEMA_TRUTH_SOURCE_META_KEY}` 必须是相对项目根路径，不允许绝对路径：{configured}")
        )
        return None, errors
    if ".." in normalized.split("/"):
        errors.append(_error(f"Schema 门禁：`@{SCHEMA_TRUTH_SOURCE_META_KEY}` 不允许包含 `..`：{configured}"))
        return None, errors

    candidate = (project_root / normalized).resolve()
    try:
        candidate.relative_to(project_root.resolve())
    except Exception:
        errors.append(_error(f"Schema 门禁：`@{SCHEMA_TRUTH_SOURCE_META_KEY}` 越界到项目外：{configured}"))
        return None, errors

    if not candidate.exists():
        errors.append(_error(f"Schema 门禁：`@{SCHEMA_TRUTH_SOURCE_META_KEY}` 指向文件不存在：{normalized}"))
        return None, errors
    if not candidate.is_file():
        errors.append(_error(f"Schema 门禁：`@{SCHEMA_TRUTH_SOURCE_META_KEY}` 不是文件：{normalized}"))
        return None, errors
    return candidate, errors


def _validate_project_schema_sync_gate(package_root: Path, project_root: Path, meta: Dict[str, str]) -> List[str]:
    errors: List[str] = []
    schema_baseline_path = package_root / "tracks/data/schema-baseline.md"
    if not schema_baseline_path.exists():
        return errors

    declared_tokens = sorted(_extract_incremental_schema_tokens(read_text(schema_baseline_path)))
    if not declared_tokens:
        return errors

    truth_schema_path, resolve_errors = _resolve_project_schema_truth_source(project_root, meta, declared_tokens)
    if resolve_errors:
        return resolve_errors
    if truth_schema_path is None:
        return errors

    truth_schema_text = read_text(truth_schema_path)
    missing = [
        token
        for token in declared_tokens
        if re.search(rf"\b{re.escape(token)}\b", truth_schema_text, flags=re.IGNORECASE) is None
    ]
    if missing:
        rel = to_rel_posix(truth_schema_path.relative_to(project_root))
        errors.append(
            _error(
                f"Schema 门禁：验收阶段需同步项目真相源 `{rel}`，但未覆盖字段/表：{', '.join(missing)}"
            )
        )
    return errors


def _ledger_states(ledger_path: Path) -> List[str]:
    states: List[str] = []
    with ledger_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            state = (row.get("state") or "").strip()
            if state:
                states.append(state)
    return states


def _is_module_completed(ledger_path: Path) -> bool:
    if not ledger_path.exists():
        return False
    states = _ledger_states(ledger_path)
    if not states:
        return False
    if not all(state in TERMINAL_TASK_STATES for state in states):
        return False
    return any(state == "DONE" for state in states)


def _collect_completed_kb_domains(package_root: Path, enabled_modules: Set[str]) -> Set[str]:
    domains: Set[str] = set()
    for module in sorted(enabled_modules):
        ledger_path = package_root / "ledgers" / module / "ledger.csv"
        if not _is_module_completed(ledger_path):
            continue
        domains |= MODULE_TO_KB_DOMAINS.get(module, set())
    return domains


def _parse_kb_paths(raw: str) -> List[str]:
    return [p.strip() for p in KB_PATH_VALUE_SPLIT_RE.split(raw or "") if p.strip()]


def _normalize_kb_path(project_root: Path, raw: str, *, meta_key: str) -> Tuple[Path | None, List[str]]:
    errors: List[str] = []
    normalized = (raw or "").replace("\\", "/").strip()
    if not normalized:
        return None, errors
    if normalized.startswith("/") or re.match(r"^[a-zA-Z]:/", normalized):
        errors.append(_error(f"知识库门禁：`@{meta_key}` 仅允许相对项目根路径，禁止绝对路径：{raw}"))
        return None, errors
    if ".." in normalized.split("/"):
        errors.append(_error(f"知识库门禁：`@{meta_key}` 不允许包含 `..`：{raw}"))
        return None, errors
    candidate = (project_root / normalized).resolve()
    try:
        candidate.relative_to(project_root.resolve())
    except Exception:
        errors.append(_error(f"知识库门禁：`@{meta_key}` 路径越界到项目外：{raw}"))
        return None, errors
    if not candidate.exists():
        errors.append(_error(f"知识库门禁：`@{meta_key}` 文件不存在：{normalized}"))
        return None, errors
    if not candidate.is_file():
        errors.append(_error(f"知识库门禁：`@{meta_key}` 必须指向文件：{normalized}"))
        return None, errors
    return candidate, errors


def _discover_auto_kb_paths(project_root: Path, domain: str) -> List[Path]:
    discovered: List[Path] = []
    seen: Set[str] = set()

    for rel in KB_DOMAIN_AUTO_CORE_PATHS.get(domain, []):
        path = project_root / rel
        if not path.exists() or not path.is_file():
            continue
        rel_key = to_rel_posix(path.relative_to(project_root))
        if rel_key in seen:
            continue
        seen.add(rel_key)
        discovered.append(path)

    modules_dir = project_root / "helloagents" / "wiki" / "modules"
    keywords = KB_DOMAIN_MODULE_FILENAME_KEYWORDS.get(domain, ())
    if modules_dir.exists() and modules_dir.is_dir() and keywords:
        for path in sorted(modules_dir.glob("*.md")):
            filename = path.name.lower()
            if not any(k in filename for k in keywords):
                continue
            rel_key = to_rel_posix(path.relative_to(project_root))
            if rel_key in seen:
                continue
            seen.add(rel_key)
            discovered.append(path)

    return discovered


def _resolve_kb_paths_for_domain(project_root: Path, meta: Dict[str, str], domain: str) -> Tuple[List[Path], List[str]]:
    meta_key = KB_SYNC_DOMAIN_META_KEYS[domain]
    raw = (meta.get(meta_key) or "").strip()
    upper = raw.upper()
    if upper in KB_SYNC_MODE_DISABLED_VALUES:
        return [], []
    if upper in KB_SYNC_MODE_AUTO_VALUES:
        return _discover_auto_kb_paths(project_root, domain), []

    errors: List[str] = []
    resolved: List[Path] = []
    seen: Set[str] = set()
    for part in _parse_kb_paths(raw):
        path, path_errors = _normalize_kb_path(project_root, part, meta_key=meta_key)
        errors.extend(path_errors)
        if path is None:
            continue
        rel_key = to_rel_posix(path.relative_to(project_root))
        if rel_key in seen:
            continue
        seen.add(rel_key)
        resolved.append(path)
    return resolved, errors


def _kb_has_package_reference(text: str, package_name: str, package_rel: str) -> bool:
    haystack = text or ""
    if package_name in haystack:
        return True
    if package_rel in haystack:
        return True
    history_pattern = re.compile(rf"helloagents/history/[0-9]{{4}}-[0-9]{{2}}/{re.escape(package_name)}/?")
    return history_pattern.search(haystack) is not None


def _validate_kb_sync_gate(
    package_root: Path,
    project_root: Path,
    meta: Dict[str, str],
    enabled_modules: Set[str],
) -> Tuple[List[str], List[str]]:
    errors: List[str] = []
    warnings: List[str] = []

    mode = (meta.get(KB_SYNC_MODE_META_KEY) or "").strip().upper()
    if mode in KB_SYNC_MODE_DISABLED_VALUES:
        return errors, warnings

    completed_domains = _collect_completed_kb_domains(package_root, enabled_modules)
    if not completed_domains:
        return errors, warnings

    package_name = package_root.name
    package_rel = to_rel_posix(package_root.relative_to(project_root))

    for domain in sorted(completed_domains):
        paths, resolve_errors = _resolve_kb_paths_for_domain(project_root, meta, domain)
        if resolve_errors:
            errors.extend(resolve_errors)
            continue

        if not paths:
            meta_key = KB_SYNC_DOMAIN_META_KEYS[domain]
            warnings.append(
                _warn(
                    f"知识库门禁[{domain}]：未发现可校验文件，已跳过（可在 `@{meta_key}` 显式配置路径）"
                )
            )
            continue

        matched: List[str] = []
        rel_candidates: List[str] = []
        for path in paths:
            rel = to_rel_posix(path.relative_to(project_root))
            rel_candidates.append(rel)
            if _kb_has_package_reference(read_text(path), package_name, package_rel):
                matched.append(rel)

        if matched:
            continue

        sample = ", ".join(rel_candidates[:4])
        more = " ..." if len(rel_candidates) > 4 else ""
        errors.append(
            _error(
                f"知识库门禁[{domain}]：对应模块台账已完成，但未发现知识库回链。"
                f"请至少在以下任一文件写入方案包引用 `{package_rel}/` 或 `{package_name}`：{sample}{more}"
            )
        )

    return errors, warnings


def _collect_ledger_paths(package_root: Path) -> List[Path]:
    ledgers_root = package_root / "ledgers"
    if not ledgers_root.exists():
        return []
    return [p for p in ledgers_root.rglob("ledger.csv") if p.is_file()]


def _normalize_package_kind(meta: Dict[str, str]) -> str:
    raw = (meta.get(PACKAGE_KIND_META_KEY) or "").strip().upper()
    return raw or PACKAGE_KIND_MAIN


def _is_parent_placeholder(value: str) -> bool:
    return (value or "").strip() in PARENT_PLACEHOLDERS


def _split_multi_values(value: str) -> List[str]:
    return [item.strip() for item in (value or "").split("|") if item.strip()]


def _parse_ha_req_list(requirement_source_md: str) -> Tuple[List[Tuple[int, str]], str, List[str]]:
    lines = (requirement_source_md or "").splitlines()

    begin_idx = next((i for i, l in enumerate(lines) if (l or "").strip() == HA_REQ_LIST_BEGIN), -1)
    if begin_idx < 0:
        return [], "no_req_list_found", []

    end_idx = next(
        (i for i, l in enumerate(lines) if i > begin_idx and (l or "").strip() == HA_REQ_LIST_END), -1
    )
    if end_idx < 0 or end_idx <= begin_idx:
        return [], "no_req_list_found", []

    items: List[Tuple[int, str]] = []
    warnings: List[str] = []
    seen: Set[int] = set()
    for line in lines[begin_idx + 1 : end_idx]:
        m = REQ_LIST_LINE_RE.match(line or "")
        if not m:
            continue
        req_id = (m.group("id") or "").upper()
        num = int(m.group("num") or "0")
        if num in seen:
            warnings.append(f"coverage: HA_REQ_LIST 重复 REQ：{req_id}")
            continue
        seen.add(num)
        items.append((num, req_id))

    if not items:
        return [], "empty_req_list", warnings

    return items, "", warnings


def _trace_id_readability_issues(trace_id: str) -> List[str]:
    raw = trace_id or ""
    stripped = raw.strip()
    if not stripped or _is_placeholder(stripped):
        return []

    issues: List[str] = []
    if raw != stripped:
        issues.append("首尾空格")
    if stripped.startswith("|") or stripped.endswith("|") or "||" in stripped:
        issues.append("空 token（|| 或首尾 |）")
    if " |" in raw or "| " in raw:
        issues.append("分隔符两侧空格")
    if "," in raw:
        issues.append("建议用 '|' 分隔")

    tokens = [t.strip() for t in re.split(r"[|,]", stripped) if t.strip()]
    seen: Set[str] = set()
    dups: Set[str] = set()
    need_upper = False
    for token in tokens:
        key = token.upper()
        if key in seen:
            dups.add(key)
        seen.add(key)
        if token != key:
            need_upper = True
    if dups:
        issues.append(f"重复 token={','.join(sorted(dups))}")
    if need_upper:
        issues.append("建议统一大写")

    return issues


def _extract_req_nums_from_trace_id(trace_id: str) -> List[int]:
    nums: List[int] = []
    seen: Set[int] = set()
    for raw in re.split(r"[|,]", (trace_id or "").strip()):
        token = (raw or "").strip()
        if not token:
            continue
        m = REQ_TOKEN_RE.match(token)
        if not m:
            continue
        num = int(m.group("num") or "0")
        if num in seen:
            continue
        seen.add(num)
        nums.append(num)
    return nums


def _coverage_report(
    package_root: Path, *, require_finalized: bool
) -> Tuple[List[str], List[str], List[str]]:
    lines: List[str] = []
    warnings: List[str] = []
    errors: List[str] = []

    req_source_path = package_root / "tracks/product/requirement-source.md"
    req_items, skip_reason, parse_warnings = _parse_ha_req_list(read_text(req_source_path))
    for w in parse_warnings:
        warnings.append(_warn(w))

    if skip_reason:
        lines.append(f"[coverage] skipped: {skip_reason}")
        warnings.append(_warn(f"coverage skipped: {skip_reason}"))
        return lines, warnings, errors

    req_display: Dict[int, str] = {num: rid for num, rid in req_items}

    covered: Set[int] = set()
    examples: Dict[int, Tuple[str, str]] = {}
    for ledger_path in _collect_ledger_paths(package_root):
        with ledger_path.open("r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                trace_id = (row.get("traceId") or "").strip()
                if not trace_id or _is_placeholder(trace_id):
                    continue
                for num in _extract_req_nums_from_trace_id(trace_id):
                    if num not in req_display:
                        continue
                    covered.add(num)
                    if num in examples:
                        continue
                    task_node_id = (row.get("task_node_id") or "").strip() or "[?]"
                    examples[num] = (task_node_id, trace_id)

    uncovered: List[int] = [num for num, _rid in req_items if num not in covered]

    lines.append(
        f"[coverage] total_req={len(req_items)} covered_req={len(covered)} uncovered_req={len(uncovered)}"
    )
    if uncovered:
        lines.append("[coverage] uncovered: " + ", ".join([req_display[n] for n in uncovered]))
    else:
        lines.append("[coverage] uncovered: (none)")

    lines.append("[coverage] mapped_examples:")
    sample_nums = [num for num, _rid in req_items if num in examples][:2]
    if not sample_nums:
        lines.append("  (none)")
    for num in sample_nums:
        task_node_id, trace_id = examples[num]
        lines.append(f"  {req_display[num]} -> {task_node_id} (traceId={trace_id})")

    if uncovered:
        uncovered_label = ", ".join([req_display[n] for n in uncovered])
        msg = f"需求覆盖：存在未覆盖 REQ-*（uncovered={uncovered_label}）"
        if require_finalized:
            errors.append(_error(msg))
        else:
            warnings.append(_warn(msg))

    return lines, warnings, errors


def _cycle_nodes_in_graph(graph: Dict[str, Set[str]]) -> Set[str]:
    indeg: Dict[str, int] = {n: 0 for n in graph}
    for src, deps in graph.items():
        for dep in deps:
            if dep not in indeg:
                continue
            indeg[dep] += 1

    queue: List[str] = [n for n, d in indeg.items() if d == 0]
    visited = 0
    while queue:
        node = queue.pop()
        visited += 1
        for dep in graph.get(node, set()):
            if dep not in indeg:
                continue
            indeg[dep] -= 1
            if indeg[dep] == 0:
                queue.append(dep)

    if visited == len(indeg):
        return set()

    return {n for n, d in indeg.items() if d > 0}


def _extract_child_refs_from_deliverable_refs(value: str) -> List[str]:
    refs: List[str] = []
    for item in _split_multi_values(value):
        if not item.startswith(CHILD_REF_PREFIX):
            continue
        ref = item[len(CHILD_REF_PREFIX) :].strip()
        if ref:
            refs.append(ref)
    return refs


def _package_rel_path(package_root: Path, project_root: Path) -> str:
    try:
        return to_rel_posix(package_root.resolve().relative_to(project_root.resolve()))
    except Exception:
        return to_rel_posix(package_root.resolve())


def _resolve_child_package_path(project_root: Path, raw_rel: str) -> Tuple[Path | None, str]:
    rel = (raw_rel or "").replace("\\", "/").strip()
    if not rel:
        return None, "空路径"
    if rel.startswith("/") or re.match(r"^[a-zA-Z]:/", rel):
        return None, f"不允许绝对路径：{raw_rel}"
    if ".." in rel.split("/"):
        return None, f"不允许包含 `..`：{raw_rel}"
    candidate = (project_root / rel).resolve()
    try:
        candidate.relative_to(project_root.resolve())
    except Exception:
        return None, f"路径越界到项目外：{raw_rel}"
    if not candidate.exists():
        return None, f"路径不存在：{rel}"
    if not candidate.is_dir():
        return None, f"目标不是目录：{rel}"
    if not (candidate / "manifest.md").exists():
        return None, f"目标缺少 manifest.md：{rel}"
    return candidate, ""


def _compute_ssot_bundle_hash(package_root: Path) -> Tuple[str | None, str]:
    parts: List[str] = []
    for rel in SSOT_REL_PATHS:
        path = package_root / rel
        if not path.exists():
            return None, f"缺少 SSOT 文件：{to_rel_posix(path)}"
        parts.append(read_text(path))
    digest = hashlib.sha256("\n\n".join(parts).encode("utf-8")).hexdigest()
    return digest, ""


def _parse_parent_ref_block(requirement_source_text: str) -> Dict[str, str]:
    lines = (requirement_source_text or "").splitlines()
    if PARENT_REF_BEGIN not in lines or PARENT_REF_END not in lines:
        return {}
    begin = lines.index(PARENT_REF_BEGIN)
    end = lines.index(PARENT_REF_END, begin + 1)
    result: Dict[str, str] = {}
    for line in lines[begin + 1 : end]:
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        result[key.strip()] = value.strip()
    return result


def _load_manifest_meta(path: Path) -> Tuple[Dict[str, str] | None, str]:
    if not path.exists():
        return None, f"缺少文件：{to_rel_posix(path)}"
    try:
        return parse_manifest_meta(read_text(path)), ""
    except Exception as e:
        return None, f"读取 manifest 失败：{to_rel_posix(path)} ({e})"


def _collect_child_ref_rows(
    package_root: Path,
) -> List[Tuple[str, int, str, str, str, List[str]]]:
    rows_with_child_refs: List[Tuple[str, int, str, str, str, List[str]]] = []
    for ledger_path in _collect_ledger_paths(package_root):
        rel = to_rel_posix(ledger_path.relative_to(package_root))
        with ledger_path.open("r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            for row_no, row in enumerate(reader, start=2):
                child_refs = _extract_child_refs_from_deliverable_refs((row.get("deliverable_refs") or "").strip())
                if not child_refs:
                    continue
                rows_with_child_refs.append(
                    (
                        rel,
                        row_no,
                        (row.get("ledger_id") or "").strip(),
                        (row.get("task_node_id") or "").strip(),
                        (row.get("state") or "").strip().upper(),
                        child_refs,
                    )
                )
    return rows_with_child_refs


def _evaluate_package_completion(
    package_root: Path,
    *,
    project_root: Path,
    memo: Dict[str, Tuple[bool, str]],
    stack: Set[str],
) -> Tuple[bool, str]:
    key = _package_rel_path(package_root, project_root)
    if key in memo:
        return memo[key]
    if key in stack:
        result = (False, f"检测到子包循环引用：{key}")
        memo[key] = result
        return result

    stack.add(key)
    ledger_paths = _collect_ledger_paths(package_root)
    if not ledger_paths:
        result = (False, f"子包缺少台账文件：{key}")
        memo[key] = result
        stack.remove(key)
        return result

    for ledger_path in ledger_paths:
        with ledger_path.open("r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                state = (row.get("state") or "").strip().upper()
                if state not in TERMINAL_TASK_STATES:
                    result = (False, f"子包台账存在未完成任务：{key}")
                    memo[key] = result
                    stack.remove(key)
                    return result

    nested_refs: Set[str] = set()
    for ledger_path in ledger_paths:
        with ledger_path.open("r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                nested_refs.update(
                    _extract_child_refs_from_deliverable_refs((row.get("deliverable_refs") or "").strip())
                )

    for nested_ref in sorted(nested_refs):
        child_root, reason = _resolve_child_package_path(project_root, nested_ref)
        if child_root is None:
            result = (False, f"子包引用不可解析：{nested_ref}（{reason}）")
            memo[key] = result
            stack.remove(key)
            return result
        child_ok, child_reason = _evaluate_package_completion(
            child_root, project_root=project_root, memo=memo, stack=stack
        )
        if not child_ok:
            result = (False, child_reason or f"子包未完成：{nested_ref}")
            memo[key] = result
            stack.remove(key)
            return result

    result = (True, "")
    memo[key] = result
    stack.remove(key)
    return result


def _validate_parent_child_links(
    package_root: Path,
    project_root: Path,
    meta: Dict[str, str],
    *,
    require_executable: bool,
    require_finalized: bool,
) -> Tuple[List[str], List[str]]:
    errors: List[str] = []
    warnings: List[str] = []
    hard_link = bool(require_executable or require_finalized)
    hard_final = bool(require_finalized)

    def emit(message: str, *, hard: bool) -> None:
        if hard:
            errors.append(_error(message))
        else:
            warnings.append(_warn(message))

    package_kind = _normalize_package_kind(meta)
    if package_kind not in {PACKAGE_KIND_MAIN, PACKAGE_KIND_CHILD}:
        errors.append(_error(f"`@{PACKAGE_KIND_META_KEY}` 非法：{package_kind}（仅支持 MAIN|CHILD）"))
        return errors, warnings

    current_package_rel = _package_rel_path(package_root, project_root)
    child_ref_rows = _collect_child_ref_rows(package_root)
    trigger = package_kind == PACKAGE_KIND_CHILD or bool(child_ref_rows)
    if not trigger:
        return errors, warnings

    parent_ssot_hash, parent_ssot_hash_error = _compute_ssot_bundle_hash(package_root)
    if parent_ssot_hash is None:
        emit(f"父子包校验：无法计算当前包 SSOT hash（{parent_ssot_hash_error}）", hard=hard_final)

    completion_memo: Dict[str, Tuple[bool, str]] = {}

    if package_kind == PACKAGE_KIND_CHILD:
        parent_package_raw = (meta.get("parent_package") or "").strip()
        parent_task_node_id = (meta.get("parent_task_node_id") or "").strip()
        parent_ledger_id = (meta.get("parent_ledger_id") or "").strip()
        parent_freeze_sha256 = (meta.get("parent_freeze_sha256") or "").strip()

        for key, value in (
            ("parent_package", parent_package_raw),
            ("parent_task_node_id", parent_task_node_id),
            ("parent_ledger_id", parent_ledger_id),
        ):
            if _is_parent_placeholder(value):
                emit(f"子包缺少 `@{key}`（当前为占位符）", hard=hard_link)

        parent_package_root: Path | None = None
        if not _is_parent_placeholder(parent_package_raw):
            parent_package_root, reason = _resolve_child_package_path(project_root, parent_package_raw)
            if parent_package_root is None:
                emit(f"子包 `@parent_package` 无法解析：{parent_package_raw}（{reason}）", hard=hard_link)
            else:
                parent_manifest_meta, manifest_error = _load_manifest_meta(parent_package_root / "manifest.md")
                if manifest_error:
                    emit(f"读取父包 manifest 失败：{manifest_error}", hard=hard_link)
                elif parent_manifest_meta is not None:
                    parent_kind = _normalize_package_kind(parent_manifest_meta)
                    if parent_kind not in {PACKAGE_KIND_MAIN, PACKAGE_KIND_CHILD}:
                        emit(
                            f"父包 `@{PACKAGE_KIND_META_KEY}` 非法：{parent_kind}（{_package_rel_path(parent_package_root, project_root)}）",
                            hard=hard_link,
                        )

                if not _is_parent_placeholder(parent_ledger_id) and not _is_parent_placeholder(parent_task_node_id):
                    parent_ledger_path = parent_package_root / "ledgers" / parent_ledger_id / "ledger.csv"
                    if not parent_ledger_path.exists():
                        emit(
                            f"父包缺少台账：`ledgers/{parent_ledger_id}/ledger.csv`（{_package_rel_path(parent_package_root, project_root)}）",
                            hard=hard_link,
                        )
                    else:
                        found_row: Dict[str, str] | None = None
                        with parent_ledger_path.open("r", encoding="utf-8-sig", newline="") as f:
                            reader = csv.DictReader(f)
                            for row in reader:
                                if (row.get("task_node_id") or "").strip() == parent_task_node_id:
                                    found_row = row
                                    break
                        if found_row is None:
                            emit(
                                f"父包台账未找到 parent_task_node_id：{parent_task_node_id}（ledger={parent_ledger_id}）",
                                hard=hard_link,
                            )
                        else:
                            parent_refs = _extract_child_refs_from_deliverable_refs(
                                (found_row.get("deliverable_refs") or "").strip()
                            )
                            if current_package_rel not in parent_refs:
                                emit(
                                    "父包未回链当前子包："
                                    f"task_node_id={parent_task_node_id} ledger={parent_ledger_id} "
                                    f"deliverable_refs 缺少 `{CHILD_REF_PREFIX}{current_package_rel}`",
                                    hard=hard_link,
                                )

                if parent_ssot_hash and not _is_parent_placeholder(parent_freeze_sha256):
                    parent_hash_now, hash_error = _compute_ssot_bundle_hash(parent_package_root)
                    if parent_hash_now is None:
                        emit(
                            f"子包漂移检测失败：无法计算父包 SSOT hash（{hash_error}）",
                            hard=hard_final,
                        )
                    elif parent_hash_now != parent_freeze_sha256:
                        emit(
                            "子包漂移检测：`@parent_freeze_sha256` 与父包当前 SSOT hash 不一致（可能口径漂移）",
                            hard=hard_final,
                        )
                elif _is_parent_placeholder(parent_freeze_sha256):
                    emit("子包缺少 `@parent_freeze_sha256`（当前为占位符）", hard=hard_final)

        req_path = package_root / "tracks" / "product" / "requirement-source.md"
        if req_path.exists():
            block = _parse_parent_ref_block(read_text(req_path))
            if not block:
                emit(
                    "子包 requirement-source 缺少 `HA_PARENT_REF` 锚点块",
                    hard=hard_link,
                )
            else:
                expected_pairs = {
                    "parent_package": parent_package_raw,
                    "parent_task_node_id": parent_task_node_id,
                    "parent_ledger_id": parent_ledger_id,
                }
                for key, value in expected_pairs.items():
                    block_value = (block.get(key) or "").strip()
                    if value and not _is_parent_placeholder(value) and block_value != value:
                        emit(
                            f"子包 requirement-source 锚点不一致：{key}={block_value}（expected={value}）",
                            hard=hard_link,
                        )
        else:
            emit("子包缺少 requirement-source.md（无法校验 HA_PARENT_REF）", hard=hard_link)

    for ledger_rel, row_no, row_ledger_id, row_task_node_id, row_state, refs in child_ref_rows:
        resolved_children: List[Tuple[str, Path]] = []
        for child_ref in refs:
            child_root, reason = _resolve_child_package_path(project_root, child_ref)
            if child_root is None:
                emit(
                    f"{ledger_rel}:{row_no} 子包引用不可解析：{child_ref}（{reason}）",
                    hard=hard_link,
                )
                continue
            resolved_children.append((child_ref, child_root))

            child_manifest_meta, manifest_error = _load_manifest_meta(child_root / "manifest.md")
            if manifest_error:
                emit(f"{ledger_rel}:{row_no} 读取子包 manifest 失败：{manifest_error}", hard=hard_link)
                continue
            if child_manifest_meta is None:
                continue

            child_kind = _normalize_package_kind(child_manifest_meta)
            if child_kind != PACKAGE_KIND_CHILD:
                emit(
                    f"{ledger_rel}:{row_no} 子包 `@package_kind` 必须为 CHILD（child={child_ref} actual={child_kind}）",
                    hard=hard_link,
                )
            child_parent_package = (child_manifest_meta.get("parent_package") or "").strip()
            child_parent_task_node_id = (child_manifest_meta.get("parent_task_node_id") or "").strip()
            child_parent_ledger_id = (child_manifest_meta.get("parent_ledger_id") or "").strip()

            if child_parent_package != current_package_rel:
                emit(
                    f"{ledger_rel}:{row_no} 子包 `@parent_package` 不一致（child={child_ref} actual={child_parent_package} expected={current_package_rel}）",
                    hard=hard_link,
                )
            if child_parent_task_node_id != row_task_node_id:
                emit(
                    f"{ledger_rel}:{row_no} 子包 `@parent_task_node_id` 不一致（child={child_ref} actual={child_parent_task_node_id} expected={row_task_node_id}）",
                    hard=hard_link,
                )
            if child_parent_ledger_id != row_ledger_id:
                emit(
                    f"{ledger_rel}:{row_no} 子包 `@parent_ledger_id` 不一致（child={child_ref} actual={child_parent_ledger_id} expected={row_ledger_id}）",
                    hard=hard_link,
                )

            child_freeze_hash = (child_manifest_meta.get("parent_freeze_sha256") or "").strip()
            if _is_parent_placeholder(child_freeze_hash):
                emit(
                    f"{ledger_rel}:{row_no} 子包缺少 `@parent_freeze_sha256`（child={child_ref}）",
                    hard=hard_final,
                )
            elif parent_ssot_hash and child_freeze_hash != parent_ssot_hash:
                emit(
                    f"{ledger_rel}:{row_no} 子包冻结 hash 与父包不一致（child={child_ref}）",
                    hard=hard_final,
                )

        if not resolved_children:
            continue

        child_all_done = True
        reasons: List[str] = []
        for child_ref, child_root in resolved_children:
            done, reason = _evaluate_package_completion(
                child_root,
                project_root=project_root,
                memo=completion_memo,
                stack=set(),
            )
            if not done:
                child_all_done = False
                if reason:
                    reasons.append(f"{child_ref}（{reason}）")
                else:
                    reasons.append(child_ref)

        if row_state == "DONE" and not child_all_done:
            reason_text = "；".join(reasons) if reasons else "存在未完成子包"
            emit(
                f"{ledger_rel}:{row_no} 父节点 state=DONE 但子包未完成（task_node_id={row_task_node_id}；{reason_text}）",
                hard=hard_final,
            )
        if row_state != "DONE" and child_all_done:
            emit(
                f"{ledger_rel}:{row_no} 子包均已完成，建议父节点回写 state=DONE（task_node_id={row_task_node_id}）",
                hard=hard_final,
            )

    return errors, warnings


def _collect_done_evidence_ids(ledger_path: Path) -> Set[str]:
    evidence_ids: Set[str] = set()
    with ledger_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            if (row.get("state") or "").strip() != "DONE":
                continue
            evidence_id = (row.get("evidence_id") or "").strip()
            if not evidence_id or _is_placeholder(evidence_id):
                continue
            evidence_ids.add(evidence_id)
    return evidence_ids


def _validate_quality_gates(package_root: Path, enabled_modules: Set[str]) -> List[str]:
    errors: List[str] = []

    prd = read_text(package_root / "tracks/product/prd.md")
    if not re.search(r"^##\s*Pre-mortem\b", prd, flags=re.IGNORECASE | re.MULTILINE):
        errors.append(_error("质量门禁：`tracks/product/prd.md` 缺少 `## Pre-mortem` 小节"))

    release_gate_path = package_root / "tracks/acceptance/release-gate.md"
    release_gate = read_text(release_gate_path)
    missing_markers = [m for m in QUALITY_GATE_RELEASE_GATE_MARKERS if m not in release_gate]
    if missing_markers:
        missing = "；".join(missing_markers)
        errors.append(_error(f"质量门禁：`tracks/acceptance/release-gate.md` 缺少六步标题结构（missing={missing}）"))

    for ledger_id in QUALITY_GATE_ACCEPTANCE_LEDGER_IDS:
        if ledger_id not in enabled_modules:
            continue
        ledger_path = package_root / "ledgers" / ledger_id / "ledger.csv"
        if not ledger_path.exists():
            continue
        done_evidence_ids = sorted(_collect_done_evidence_ids(ledger_path))
        if not done_evidence_ids:
            continue
        if not any(eid in release_gate for eid in done_evidence_ids):
            errors.append(
                _error(
                    f"质量门禁：`tracks/acceptance/release-gate.md` 未回链 `{ledger_id}` 的 DONE evidence_id（至少需要 1 个）"
                )
            )

    return errors


def _validate_ledgers(
    package_root: Path,
    enabled_modules: Set[str],
    *,
    project_root: Path,
    require_executable: bool,
    require_finalized: bool,
    plan_topology: str,
) -> Tuple[List[str], List[str]]:
    errors: List[str] = []
    warnings: List[str] = []

    try:
        package_prefix = to_rel_posix(package_root.relative_to(project_root)).rstrip("/")
    except Exception:
        package_prefix = ""
    package_prefix_with_slash = f"{package_prefix}/" if package_prefix else ""
    meta_reserved_owners: Dict[str, Set[str]] = {}

    ledger_paths = _collect_ledger_paths(package_root)
    ledger_scopes: Dict[str, List[str]] = {}
    task_node_id_sources: Dict[str, Set[str]] = {}
    ledger_deps: Dict[str, Set[str]] = {}

    for ledger_path in ledger_paths:
        label = to_rel_posix(ledger_path.relative_to(package_root))
        ledger_id, lane, row_errors, row_warnings = _read_ledger_write_scope(ledger_path, label)
        errors.extend(row_errors)
        warnings.extend(row_warnings)

        expected_ledger_id = to_rel_posix(ledger_path.relative_to(package_root / "ledgers").parent)
        expected_lane = expected_ledger_id.split("/", 1)[0] if "/" in expected_ledger_id else expected_ledger_id

        if not ledger_id:
            errors.append(_error(f"ledger_id 为空：{label}"))
            ledger_id = expected_ledger_id
        if ledger_id != expected_ledger_id:
            errors.append(
                _error(
                    f"ledger_id 与目录不一致：{label}（csv={ledger_id}，dir={expected_ledger_id}）"
                )
            )
        if not lane:
            errors.append(_error(f"lane 为空：{label}"))
            lane = expected_lane
        if lane != expected_lane:
            errors.append(_error(f"lane 与 ledger_id 不一致：{label}（lane={lane}，expected={expected_lane}）"))
        rows: List[Dict[str, str]] = []
        with ledger_path.open("r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            rows = [dict(r) for r in reader]

        deps_union: Set[str] = set()
        for row in rows:
            raw_deps = (row.get("depends_on_ledgers") or "").strip()
            if not raw_deps or raw_deps.upper() in DEPENDS_ON_PLACEHOLDERS:
                continue
            for part in KB_PATH_VALUE_SPLIT_RE.split(raw_deps):
                token = (part or "").strip()
                if not token or token.upper() in DEPENDS_ON_PLACEHOLDERS:
                    continue
                deps_union.add(token)
        ledger_deps[expected_ledger_id] = deps_union

        trace_issue_samples: List[str] = []
        for row in rows:
            trace_id_raw = (row.get("traceId") or "")
            issues = _trace_id_readability_issues(trace_id_raw)
            if not issues:
                continue
            row_task_id = (row.get("task_id") or "").strip() or "[?]"
            row_task_node_id = (row.get("task_node_id") or "").strip() or "[?]"
            trace_issue_samples.append(
                f"task_id={row_task_id} task_node_id={row_task_node_id} issues={'/'.join(issues)} traceId={trace_id_raw.strip() or '[?]'}"
            )
        if trace_issue_samples:
            sample = "；".join(trace_issue_samples[:2])
            more = " ..." if len(trace_issue_samples) > 2 else ""
            warnings.append(
                _warn(f"{label}: traceId 语法/可读性告警（count={len(trace_issue_samples)}），示例：{sample}{more}")
            )

        if plan_topology == "TREE":
            ledger_task_nodes = {
                (r.get("task_node_id") or "").strip()
                for r in rows
                if (r.get("task_node_id") or "").strip() and not _is_placeholder((r.get("task_node_id") or "").strip())
            }
            for task_node_id in sorted(ledger_task_nodes):
                if task_node_id.endswith("."):
                    errors.append(_error(f"{label}: task_node_id 不允许以 '.' 结尾：{task_node_id}"))
                    continue
                parts = task_node_id.split(".")
                if any(not p for p in parts):
                    errors.append(_error(f"{label}: task_node_id 层级编码非法（空段）：{task_node_id}"))
                    continue
                depth = len(parts)
                for seg in parts[1:]:
                    if not seg.isdigit() or int(seg) <= 0:
                        errors.append(_error(f"{label}: task_node_id 子段必须为正整数：{task_node_id}"))
                        break
                if depth > 3:
                    msg = f"{label}: TREE 深度建议不要超过 3（depth={depth} task_node_id={task_node_id}）"
                    if require_finalized and depth >= 5:
                        errors.append(_error(msg))
                    else:
                        warnings.append(_warn(msg))
                if "." in task_node_id:
                    parent = task_node_id.rsplit(".", 1)[0]
                    if parent and parent not in ledger_task_nodes:
                        msg = f"{label}: TREE 子节点缺少父节点行：{task_node_id} -> {parent}"
                        if require_finalized:
                            errors.append(_error(msg))
                        else:
                            warnings.append(_warn(msg))

            # 父子状态一致性校验：父节点的 state 必须与其“直接子节点”汇总结果一致。
            # 默认只给 warning；在 --require-finalized 下 hard fail（避免误伤仍在执行中的包）。
            node_states: Dict[str, str] = {}
            for row in rows:
                task_node_id = (row.get("task_node_id") or "").strip()
                if not task_node_id or task_node_id not in ledger_task_nodes:
                    continue
                node_states[task_node_id] = (row.get("state") or "").strip().upper() or "TODO"

            def _aggregate_child_states(child_states: List[str]) -> str:
                states = [s.strip().upper() for s in child_states if s.strip()]
                if any(s == "BLOCKED" for s in states):
                    return "BLOCKED"
                if any(s == "DOING" for s in states):
                    return "DOING"
                if any(s == "TODO" for s in states):
                    return "TODO"
                if any(s == "DONE" for s in states):
                    return "DONE"
                return "SKIPPED"

            parent_to_children: Dict[str, List[str]] = {}
            for task_node_id in ledger_task_nodes:
                if "." not in task_node_id:
                    continue
                parent = task_node_id.rsplit(".", 1)[0]
                if parent:
                    parent_to_children.setdefault(parent, []).append(task_node_id)

            for parent in sorted(parent_to_children.keys()):
                parent_state = (node_states.get(parent) or "").strip().upper()
                if not parent_state:
                    continue
                children = parent_to_children.get(parent) or []
                child_states = [(node_states.get(c) or "").strip().upper() or "TODO" for c in children]
                expected = _aggregate_child_states(child_states)
                if parent_state == expected:
                    continue
                msg = (
                    f"{label}: TREE 父子 state 不一致：parent={parent} state={parent_state} expected={expected}"
                )
                if require_finalized:
                    errors.append(_error(msg))
                else:
                    warnings.append(_warn(msg))

        write_scope_value = ""
        for row in rows:
            ws = (row.get("write_scope") or "").strip()
            if ws and not _is_placeholder(ws):
                write_scope_value = ws
                break
            if ws:
                write_scope_value = ws

        for row in rows:
            task_node_id = (row.get("task_node_id") or "").strip()
            if task_node_id and not _is_placeholder(task_node_id):
                task_node_id_sources.setdefault(task_node_id, set()).add(expected_ledger_id)
                if plan_topology == "TREE":
                    depth = len(task_node_id.split("."))
                    if depth >= 3:
                        upstream_freeze_refs = (row.get("upstream_freeze_refs") or "").strip()
                        if _is_placeholder(upstream_freeze_refs) or not _has_freeze_anchor_ref(
                            upstream_freeze_refs
                        ):
                            row_task_id = (row.get("task_id") or "").strip() or "[?]"
                            msg = (
                                f"{label}: TREE 深层联动：depth>=3 的任务 upstream_freeze_refs 必须包含 '#锚点' 引用"
                                f"（示例：tracks/data/interaction-model.md#子模块-...；task_id={row_task_id} task_node_id={task_node_id}）"
                            )
                            if not _is_placeholder(upstream_freeze_refs):
                                msg += f" upstream_freeze_refs={upstream_freeze_refs}"
                            if require_finalized:
                                errors.append(_error(msg))
                            else:
                                warnings.append(_warn(msg))

            if not require_finalized:
                continue

            state = (row.get("state") or "").strip()
            if state not in TERMINAL_TASK_STATES:
                continue
            if state != "DONE":
                continue

            trace_id = (row.get("traceId") or "").strip()
            evidence_id = (row.get("evidence_id") or "").strip()
            deliverable_refs = (row.get("deliverable_refs") or "").strip()
            row_task_id = (row.get("task_id") or "").strip() or "[?]"
            row_task_node_id = (row.get("task_node_id") or "").strip() or "[?]"

            if _is_placeholder(trace_id):
                errors.append(
                    _error(f"{label}: DONE 行 traceId 仍为占位符（task_id={row_task_id}, task_node_id={row_task_node_id}）")
                )
            if _is_placeholder(evidence_id):
                errors.append(
                    _error(
                        f"{label}: DONE 行 evidence_id 仍为占位符（task_id={row_task_id}, task_node_id={row_task_node_id}）"
                    )
                )
            if _is_placeholder(deliverable_refs):
                errors.append(
                    _error(
                        f"{label}: DONE 行 deliverable_refs 仍为占位符（task_id={row_task_id}, task_node_id={row_task_node_id}）"
                    )
                )
        if _is_placeholder(write_scope_value):
            if require_executable:
                errors.append(_error(f"write_scope 仍为占位符：{label}"))
            continue

        syntax_errors = _validate_write_scope_syntax(write_scope_value, project_root=project_root)
        if syntax_errors:
            errors.extend([_error(f"{label}: {e}") for e in syntax_errors])
            continue

        items = [i.replace("\\", "/") for i in _split_write_scope(write_scope_value)]
        ledger_scopes[ledger_id] = items

        reserved_items: List[Tuple[str, str]] = []
        for item in items:
            if not package_prefix_with_slash:
                continue
            if not item.startswith(package_prefix_with_slash):
                continue
            inside = item[len(package_prefix_with_slash) :]
            if inside in RESERVED_META_PATHS:
                reserved_items.append((item, inside))
        if reserved_items:
            if lane != "meta":
                for item, _inside in reserved_items:
                    errors.append(_error(f"非 meta 台账不允许写入保留文件：{ledger_id} -> {item}"))
            else:
                meta_reserved_owners.setdefault(ledger_id, set()).update({inside for _item, inside in reserved_items})

    known_ledgers: Set[str] = set(ledger_deps.keys())
    missing_dep_edges: List[str] = []
    for src in sorted(known_ledgers):
        for dep in sorted(ledger_deps.get(src) or set()):
            if dep in known_ledgers:
                continue
            missing_dep_edges.append(f"{src}->{dep}")
    if missing_dep_edges:
        sample = ", ".join(missing_dep_edges[:6])
        more = " ..." if len(missing_dep_edges) > 6 else ""
        msg = f"depends_on_ledgers 指向不存在台账（count={len(missing_dep_edges)} sample={sample}{more}）"
        if require_finalized:
            errors.append(_error(msg))
        else:
            warnings.append(_warn(msg))

    cycle_nodes = _cycle_nodes_in_graph(ledger_deps)
    if cycle_nodes:
        nodes = ", ".join(sorted(cycle_nodes))
        msg = f"depends_on_ledgers 存在循环依赖（nodes={nodes}）"
        if require_finalized:
            errors.append(_error(msg))
        else:
            warnings.append(_warn(msg))

    duplicated_task_node_ids = sorted([k for k, v in task_node_id_sources.items() if len(v) > 1])
    for task_node_id in duplicated_task_node_ids:
        ledgers = ", ".join(sorted(task_node_id_sources.get(task_node_id) or []))
        msg = f"task_node_id 跨台账重复：{task_node_id}（{ledgers}）"
        if require_finalized:
            errors.append(_error(msg))
        else:
            warnings.append(_warn(msg))

    if len(meta_reserved_owners) > 1:
        details = "; ".join(
            [f"{ledger_id}({','.join(sorted(items))})" for ledger_id, items in sorted(meta_reserved_owners.items())]
        )
        errors.append(_error(f"保留文件仅允许 1 本 meta 台账占用：{details}"))

    errors.extend([_error(e) for e in _validate_write_scope_mutex(ledger_scopes)])
    return errors, warnings


def _validate_frozen_contracts(
    package_root: Path,
    *,
    enabled_modules: Set[str],
) -> List[str]:
    if not {"frontend/static", "backend/implementation"}.issubset(enabled_modules):
        return []

    errors: List[str] = []

    contract_freeze_ledger = package_root / "ledgers" / "integration" / "contract-freeze" / "ledger.csv"
    if not contract_freeze_ledger.exists():
        errors.append(_error("缺少冻结载体台账：ledgers/integration/contract-freeze/ledger.csv（请先 harden）"))

    def check_frozen_doc(rel: str) -> None:
        path = (package_root / rel).resolve()
        if not path.exists():
            errors.append(_error(f"缺少文件：{rel}"))
            return
        text = read_text(path)
        hits: Set[str] = set()
        for token in FROZEN_CONTRACT_FORBIDDEN_TOKENS:
            if token in text:
                hits.add(token)
        if SSOT_CLARIFIED_MUSTACHE_RE.search(text):
            hits.add("{{...}}")
        if hits:
            items = ", ".join(sorted(hits))
            errors.append(_error(f"冻结契约未完成：{rel} 仍包含占位符（{items}）"))

    check_frozen_doc("tracks/backend/api-spec.md")
    check_frozen_doc("tracks/frontend/implementation-and-interaction.md")
    check_frozen_doc("tracks/integration/fe-be-contract.md")

    contract_path = package_root / "tracks" / "integration" / "fe-be-contract.md"
    if contract_path.exists():
        contract_text = read_text(contract_path)
        if not FROZEN_CONTRACT_PARALLEL_READY_TRUE_RE.search(contract_text):
            errors.append(_error("冻结契约未完成：tracks/integration/fe-be-contract.md 必须包含 `parallel_ready=TRUE`"))

    handoff_path = package_root / "outputs" / "integration" / "fe-be-handoff.md"
    if not handoff_path.exists():
        errors.append(_error("缺少文件：outputs/integration/fe-be-handoff.md（harden 默认应生成）"))

    def check_depends_on(ledger_rel: str, *, required: str) -> None:
        ledger_path = (package_root / ledger_rel).resolve()
        if not ledger_path.exists():
            errors.append(_error(f"缺少台账：{ledger_rel}"))
            return
        with ledger_path.open("r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            rows = list(reader)
        if not rows:
            errors.append(_error(f"台账为空：{ledger_rel}"))
            return
        missing_rows: List[str] = []
        found = False
        for idx, row in enumerate(rows):
            raw = (row.get("depends_on_ledgers") or "").strip()
            if not raw or raw.upper() in DEPENDS_ON_PLACEHOLDERS:
                continue
            tokens = {p.strip() for p in KB_PATH_VALUE_SPLIT_RE.split(raw) if p.strip()}
            if required in tokens:
                found = True
                continue
            task_id = (row.get("task_id") or "").strip()
            task_node_id = (row.get("task_node_id") or "").strip()
            missing_rows.append(f"row={idx+2} task_id={task_id or '[?]'} task_node_id={task_node_id or '[?]'}")
        if not found:
            errors.append(_error(f"台账依赖缺失：{ledger_rel} 必须依赖 `{required}`"))
        if missing_rows:
            sample = ", ".join(missing_rows[:3])
            more = " ..." if len(missing_rows) > 3 else ""
            errors.append(_error(f"台账依赖不一致：{ledger_rel} 存在未依赖 `{required}` 的行（sample={sample}{more}）"))

    check_depends_on("ledgers/frontend/static/ledger.csv", required="integration/contract-freeze")
    check_depends_on("ledgers/backend/implementation/ledger.csv", required="integration/contract-freeze")

    return errors


def main() -> int:
    configure_utf8_io()
    parser = argparse.ArgumentParser(description="验证 HelloAgents v9 方案包（SSOT + 可选模块 + ledgers）")
    parser.add_argument("package", nargs="?", help="方案包目录或方案包名（不传则默认最新）")
    parser.add_argument("--path", default=".", help="项目根目录（默认当前目录）")
    parser.add_argument("--require-executable", action="store_true", help="要求 write_scope 已填写且可判重")
    parser.add_argument(
        "--require-clarified",
        action="store_true",
        help="严格澄清完成门禁：SSOT 禁止占位符/未完成项/UNRESOLVED/CONFIRM（建议与 --require-executable 搭配）",
    )
    parser.add_argument(
        "--require-finalized",
        action="store_true",
        help="强门禁：在 require-executable 基础上，要求 DONE 行 traceId/evidence_id/deliverable_refs 非占位符、task_node_id 跨台账不重复，并按已完成模块校验 schema 与知识库同步",
    )
    parser.add_argument(
        "--require-quality-gates",
        action="store_true",
        help="可选硬门禁：反西瓜六步结构 + evidence 回链（默认关闭；建议与 --require-finalized 搭配）",
    )
    parser.add_argument(
        "--require-frozen-contracts",
        action="store_true",
        help="强门禁：FULLSTACK 同时启用 FE+BE 时，必须先完成契约冻结（api-spec / implementation-and-interaction / fe-be-contract），并要求 `parallel_ready=TRUE`",
    )
    args = parser.parse_args()

    project_root = Path(args.path).resolve()
    package_root = resolve_package_path(project_root, args.package)

    manifest_path = package_root / "manifest.md"
    if not manifest_path.exists():
        print(_error(f"缺少文件：{manifest_path}"))
        return 1

    meta = parse_manifest_meta(read_text(manifest_path))
    try:
        enabled_modules = enabled_modules_from_manifest_meta(meta)
    except ValueError as e:
        print(_error(str(e)))
        return 1
    meta_errors: List[str] = []
    plan_topology = "FLAT"
    try:
        plan_topology = effective_plan_topology(meta)
    except ValueError as e:
        meta_errors.append(_error(str(e)))
    execution_master = (meta.get("execution_master") or "LEDGER_MASTER").strip()
    if execution_master != "LEDGER_MASTER":
        meta_errors.append(_error(f"当前仅支持 `@execution_master=LEDGER_MASTER`，发现：{execution_master}"))

    expected_files = _expected_files_for_modules(enabled_modules)
    missing = [rel for rel in expected_files if not (package_root / rel).exists()]
    if missing:
        for rel in missing:
            print(_error(f"缺少文件：{rel}"))
        return 1

    require_executable = bool(args.require_executable or args.require_finalized)
    require_clarified = bool(args.require_clarified or args.require_finalized)
    if require_executable and not (package_root / "outputs" / "plan-tree.html").exists():
        meta_errors.append(_error("缺少文件：outputs/plan-tree.html（请先运行 harden_package.py 刷新输出视图）"))

    ssot_errors = _validate_ssot_dependency(package_root)
    ssot_clarified_errors = _validate_ssot_clarified(package_root) if require_clarified else []
    ssot_auto_draft_errors = _validate_ssot_auto_draft_removed(package_root) if args.require_finalized else []
    consumer_errors = _validate_consumer_references(package_root, enabled_modules)
    schema_migration_errors = _validate_schema_migration_gate(package_root)
    project_schema_sync_errors = (
        _validate_project_schema_sync_gate(package_root, project_root, meta) if args.require_finalized else []
    )
    kb_sync_errors, kb_sync_warnings = (
        _validate_kb_sync_gate(package_root, project_root, meta, enabled_modules) if args.require_finalized else ([], [])
    )
    parent_child_errors, parent_child_warnings = _validate_parent_child_links(
        package_root,
        project_root,
        meta,
        require_executable=require_executable,
        require_finalized=bool(args.require_finalized),
    )
    minreq_errors, minreq_warnings = _validate_minimal_required_integration(
        package_root,
        meta=meta,
        enabled_modules=enabled_modules,
        require_executable=require_executable,
        require_finalized=bool(args.require_finalized),
    )
    ledger_errors, ledger_warnings = _validate_ledgers(
        package_root,
        enabled_modules,
        project_root=project_root,
        require_executable=require_executable,
        require_finalized=bool(args.require_finalized),
        plan_topology=plan_topology,
    )
    coverage_lines, coverage_warnings, coverage_errors = _coverage_report(
        package_root, require_finalized=bool(args.require_finalized)
    )
    quality_errors = _validate_quality_gates(package_root, enabled_modules) if args.require_quality_gates else []
    frozen_contract_errors = (
        _validate_frozen_contracts(package_root, enabled_modules=enabled_modules) if args.require_frozen_contracts else []
    )

    errors = (
        meta_errors
        + ssot_errors
        + ssot_clarified_errors
        + ssot_auto_draft_errors
        + consumer_errors
        + schema_migration_errors
        + project_schema_sync_errors
        + kb_sync_errors
        + parent_child_errors
        + minreq_errors
        + ledger_errors
        + coverage_errors
        + quality_errors
        + frozen_contract_errors
    )
    for w in ledger_warnings:
        print(w)
    for w in kb_sync_warnings:
        print(w)
    for w in parent_child_warnings:
        print(w)
    for w in minreq_warnings:
        print(w)
    for w in coverage_warnings:
        print(w)
    for line in coverage_lines:
        print(line)
    if errors:
        for e in errors:
            print(e)
        return 1

    print(_ok(f"验证通过：{package_root}"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
