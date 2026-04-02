#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""HelloAgents_v8 CSV 执行模式公共能力。"""

from __future__ import annotations

import re
import sys
from dataclasses import dataclass
from pathlib import Path

sys.dont_write_bytecode = True

SCRIPT_DIR = Path(__file__).resolve().parent
ROOT_SCRIPTS_DIR = SCRIPT_DIR.parent
if str(ROOT_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_SCRIPTS_DIR))

from status_sync_common import (  # noqa: E402
    normalize_rel_path,
    normalize_text,
    read_csv_rows,
    split_note_tokens,
    write_csv_rows,
)

CSV_STATE_ENUMS = {
    "dev_state": {"未开始", "进行中", "已完成"},
    "review_initial_state": {"未开始", "进行中", "已完成"},
    "review_regression_state": {"未开始", "进行中", "已完成"},
    "git_state": {"未提交", "已提交"},
}
CSV_HELPER_FIELDS = [
    "task_node_id",
    "traceId",
    "interface_id",
    "evidence_id",
    "release_gate_refs",
    "task_status_snapshot",
    "notes",
]


@dataclass
class IssueContext:
    repo_root: Path
    csv_path: Path
    fieldnames: list[str]
    rows: list[dict[str, str]]
    row_index: int

    @property
    def row(self) -> dict[str, str]:
        return self.rows[self.row_index]

    @property
    def issue_id(self) -> str:
        return normalize_text(self.row.get("id", ""))

    @property
    def title(self) -> str:
        return normalize_text(self.row.get("title", ""))


def resolve_repo_root(repo_root: str) -> Path:
    return Path(repo_root or ".").resolve()


def resolve_path(repo_root: Path, value: str) -> Path:
    path = Path(value)
    return path.resolve() if path.is_absolute() else (repo_root / path).resolve()


def ensure_fieldnames(fieldnames: list[str], extra_fields: list[str]) -> list[str]:
    merged = list(fieldnames)
    for field in extra_fields:
        if field not in merged:
            merged.append(field)
    return merged


def load_issue(csv_path: str, issue_id: str, repo_root: str = ".") -> IssueContext:
    root = resolve_repo_root(repo_root)
    abs_csv = resolve_path(root, csv_path)
    if not abs_csv.exists():
        raise SystemExit(f"CSV 不存在：{abs_csv}")
    fieldnames, rows = read_csv_rows(abs_csv)
    normalized_id = normalize_text(issue_id)
    if not normalized_id:
        raise SystemExit("缺少参数：--id")
    matches = [index for index, row in enumerate(rows) if normalize_text(row.get("id", "")) == normalized_id]
    if not matches:
        raise SystemExit(f"未在 CSV 中找到 id={normalized_id}")
    if len(matches) > 1:
        raise SystemExit(f"CSV 中存在重复 id={normalized_id}（{len(matches)} 行）")
    return IssueContext(
        repo_root=root,
        csv_path=abs_csv,
        fieldnames=ensure_fieldnames(fieldnames, CSV_HELPER_FIELDS),
        rows=rows,
        row_index=matches[0],
    )


def write_issue(ctx: IssueContext) -> None:
    ctx.fieldnames = ensure_fieldnames(ctx.fieldnames, CSV_HELPER_FIELDS)
    write_csv_rows(ctx.csv_path, ctx.fieldnames, ctx.rows)


def split_semicolon_like(value: str) -> list[str]:
    normalized = (value or "").replace("\r\n", "\n").replace("\r", "\n")
    normalized = normalized.replace("；", ";").replace("，", ",")
    parts: list[str] = []
    for line in normalized.split("\n"):
        for part in line.split(";"):
            text = normalize_text(part)
            if text:
                parts.append(text)
    return parts


def redact_sensitive(text: str) -> str:
    if not text:
        return ""
    redacted = str(text)
    redacted = re.sub(
        r"(?i)\b(password|passwd|pwd|token|secret|api[-_]?key|access[-_]?token|refresh[-_]?token)(\s*[:=]\s*)([^\s;]+)",
        r"\1\2<REDACTED>",
        redacted,
    )
    return re.sub(r"(?i)\bBearer\s+[A-Za-z0-9._-]+", "Bearer <REDACTED>", redacted)


def infer_module_from_refs(refs: str, issue_id: str) -> str:
    text = refs or ""
    for pattern in (r"evidence/([^/]+)/", r"老His源码/([^/]+)/"):
        match = re.search(pattern, text)
        if match:
            return normalize_text(match.group(1)) or "Misc"
    return "Report" if normalize_text(issue_id).upper().startswith("RPT") else "Misc"


def slugify(value: str) -> str:
    slug = normalize_text(value).replace("_", "-").replace(" ", "-")
    slug = re.sub(r"[^0-9A-Za-z\u4e00-\u9fff-]+", "-", slug)
    slug = re.sub(r"-+", "-", slug).strip("-").lower()
    return slug[:48] or "issue"


def infer_slug_from_title(title: str, issue_id: str) -> str:
    text = normalize_text(title)
    for pattern in (r"（([^（）]+)）", r"\(([^()]+)\)"):
        match = re.search(pattern, text)
        if match:
            slug = slugify(match.group(1))
            if slug:
                return slug
    return slugify(issue_id)


def relative_or_abs(repo_root: Path, path_value: Path | str) -> str:
    path = Path(path_value) if not isinstance(path_value, Path) else path_value
    try:
        return path.resolve().relative_to(repo_root).as_posix()
    except ValueError:
        return path.resolve().as_posix()


def update_state_field(row: dict[str, str], field: str, value: str) -> None:
    if field not in CSV_STATE_ENUMS:
        raise SystemExit(f"不支持通过 --set 更新字段：{field}")
    normalized = normalize_text(value)
    if normalized not in CSV_STATE_ENUMS[field]:
        allowed = "/".join(sorted(CSV_STATE_ENUMS[field]))
        raise SystemExit(f"字段 {field} 只允许：{allowed}，当前收到：{normalized}")
    row[field] = normalized
    if field == "dev_state":
        row["task_status_snapshot"] = {"未开始": "[ ]", "进行中": "[ ]", "已完成": "[√]"}[normalized]


def append_note(row: dict[str, str], note: str) -> None:
    text = normalize_text(note)
    if not text:
        return
    tokens = split_note_tokens(row.get("notes", ""))
    if text not in tokens:
        tokens.append(text)
    row["notes"] = "; ".join(tokens)


def issue_summary(ctx: IssueContext) -> dict[str, object]:
    row = ctx.row
    refs = [normalize_rel_path(item) for item in split_semicolon_like(row.get("refs", ""))]
    return {
        "id": ctx.issue_id,
        "title": ctx.title,
        "area": normalize_text(row.get("area", "")),
        "phase": normalize_text(row.get("phase", "")),
        "priority": normalize_text(row.get("priority", "")),
        "csv_path": relative_or_abs(ctx.repo_root, ctx.csv_path),
        "task_node_id": normalize_text(row.get("task_node_id", "")),
        "traceId": normalize_text(row.get("traceId", "")),
        "interface_id": normalize_text(row.get("interface_id", "")),
        "evidence_id": normalize_text(row.get("evidence_id", "")),
        "release_gate_refs": normalize_text(row.get("release_gate_refs", "")),
        "states": {
            field: normalize_text(row.get(field, ""))
            for field in ["dev_state", "review_initial_state", "review_regression_state", "git_state"]
        },
        "description": redact_sensitive(row.get("description", "")),
        "acceptance_criteria": redact_sensitive(row.get("acceptance_criteria", "")),
        "review_initial_requirements": redact_sensitive(row.get("review_initial_requirements", "")),
        "review_regression_requirements": redact_sensitive(row.get("review_regression_requirements", "")),
        "refs": refs,
        "notes_tokens": split_note_tokens(row.get("notes", "")),
    }


def markdown_list(items: list[str], empty_text: str) -> list[str]:
    if not items:
        return [f"- {empty_text}"]
    return [f"- {item}" for item in items]
