#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""HelloAgents_v8 task / CSV 状态同步公共能力。"""

from __future__ import annotations

import csv
import hashlib
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable

TASK_HEADER_RE = re.compile(r"^###\s+([0-9]+(?:\.[0-9]+)*)\s+(.+?)\s*$")
TASK_CHECKBOX_RE = re.compile(r"^-\s+\[([ √X\-?])\]\s+(.+?)\s*$")
TASK_NODE_MARKER_RE = re.compile(r"^\s*<!--\s*HA_TASK_NODE_ID:\s*([^>]+?)\s*-->\s*$")
TRACK_REF_RE = re.compile(r"^-\s+@track:\s+(.+?)\s*$")
META_LINE_RE = re.compile(r"^>\s*\*\*@(?P<key>[a-zA-Z0-9_]+):\*\*\s*(?P<value>.*)\s*$")

SYNC_MODE_CODES = {"OFF", "TASK_MASTER", "CSV_MASTER", "LEDGER_MASTER"}
CONFLICT_POLICY_CODES = {"REPORT_AND_STOP", "PREFER_TASK", "PREFER_CSV"}
TASK_NODE_ID_STRATEGY_CODES = {"AUTO_NUMBER", "TRACE_INTERFACE_NUMBER", "MANUAL"}
CSV_BINDING_MODE_CODES = {"STRICT", "RELAXED"}

TASK_STATUS_TO_DEV_STATE = {
    " ": "未开始",
    "?": "未开始",
    "√": "已完成",
    "X": "进行中",
    "-": "未开始",
}
CSV_DEV_STATE_TO_TASK_STATUS = {
    "未开始": " ",
    "进行中": " ",
    "已完成": "√",
}


@dataclass
class TaskNode:
    task_id: str
    title: str
    node_id: str = ""
    status_char: str = " "
    refs: list[str] = field(default_factory=list)
    checkbox_texts: list[str] = field(default_factory=list)
    start_line: int = 0
    end_line: int = 0
    header_index: int = -1
    marker_index: int = -1
    first_checkbox_index: int = -1
    first_content_index: int = -1

    def semantic_tokens(self) -> list[str]:
        tokens = [token for token in re.findall(r"`([^`]+)`", self.title) if token]
        return [normalize_text(token) for token in tokens if normalize_text(token)]

    def normalized_title(self) -> str:
        return normalize_text(re.sub(r"`([^`]+)`", r"\1", self.title))


def normalize_text(value: str) -> str:
    text = str(value or "")
    text = text.replace("\u00a0", " ")
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def normalize_enum_code(value: str) -> str:
    normalized = normalize_text(value).strip("`")
    if not normalized:
        return ""
    return normalized.split("（", 1)[0].split("(", 1)[0].replace("-", "_").replace(" ", "_").upper()


def normalize_rel_path(path_value: str) -> str:
    return str(path_value or "").replace("\\", "/").strip()


def short_hash(parts: Iterable[str], length: int = 12) -> str:
    payload = "|".join(normalize_text(part) for part in parts if normalize_text(part))
    if not payload:
        payload = "empty"
    return hashlib.sha1(payload.encode("utf-8")).hexdigest()[:length]


def slugify(value: str, max_length: int = 48) -> str:
    text = normalize_text(value).lower()
    text = text.replace("/", "-")
    text = re.sub(r"[^0-9a-z\u4e00-\u9fff_-]+", "-", text)
    text = re.sub(r"-+", "-", text).strip("-")
    if not text:
        return "task"
    return text[:max_length].rstrip("-") or "task"


def extract_metadata(content: str, allowed_keys: set[str] | None = None) -> dict[str, str]:
    meta: dict[str, str] = {}
    for match in META_LINE_RE.finditer(content or ""):
        key = match.group("key")
        if allowed_keys and key not in allowed_keys:
            continue
        meta[key] = normalize_text(match.group("value"))
    return meta


def split_note_tokens(notes: str) -> list[str]:
    return [token.strip() for token in re.split(r"[;；\n]+", notes or "") if token.strip()]


def upsert_note_token(notes: str, key: str, value: str) -> str:
    if not key:
        return normalize_text(notes)
    tokens = split_note_tokens(notes)
    prefix = f"{key}="
    filtered = [token for token in tokens if not token.startswith(prefix)]
    filtered.append(f"{key}={value}")
    return "; ".join(filtered)


def parse_task_nodes(task_content: str) -> list[TaskNode]:
    nodes: list[TaskNode] = []
    current: TaskNode | None = None
    in_refs = False

    def flush(end_line_no: int) -> None:
        nonlocal current, in_refs
        if current is None:
            return
        current.end_line = end_line_no
        nodes.append(current)
        current = None
        in_refs = False

    lines = (task_content or "").splitlines()
    for index, raw_line in enumerate(lines):
        line_no = index + 1
        header_match = TASK_HEADER_RE.match(raw_line)
        if header_match:
            flush(line_no - 1)
            current = TaskNode(
                task_id=normalize_text(header_match.group(1)),
                title=normalize_text(header_match.group(2)),
                start_line=line_no,
                end_line=line_no,
                header_index=index,
            )
            continue
        if current is None:
            continue
        marker_match = TASK_NODE_MARKER_RE.match(raw_line)
        if marker_match:
            current.node_id = normalize_text(marker_match.group(1))
            current.marker_index = index
            continue
        if not normalize_text(raw_line):
            continue
        if current.first_content_index < 0:
            current.first_content_index = index
        if normalize_text(raw_line) == "Refs:":
            in_refs = True
            continue
        if in_refs:
            track_match = TRACK_REF_RE.match(raw_line)
            if track_match:
                current.refs.append(normalize_text(track_match.group(1)))
                continue
            in_refs = False
        item_match = TASK_CHECKBOX_RE.match(raw_line)
        if item_match:
            if current.first_checkbox_index < 0:
                current.first_checkbox_index = index
                current.status_char = item_match.group(1)
            current.checkbox_texts.append(normalize_text(item_match.group(2)))
    flush(len(lines))
    return nodes


def _semantic_keys(node: TaskNode) -> list[tuple[str, str]]:
    keys: list[tuple[str, str]] = []
    token_values = node.semantic_tokens()
    if token_values:
        keys.append(("tokens", "|".join(token_values)))
    if node.refs:
        keys.append(("refs", "|".join(normalize_rel_path(ref) for ref in node.refs)))
    if token_values and node.refs:
        keys.append(("token_refs", "|".join(token_values + [normalize_rel_path(ref) for ref in node.refs])))
    if node.checkbox_texts:
        keys.append(("checkboxes", "|".join(normalize_text(item) for item in node.checkbox_texts[:2])))
    title_key = node.normalized_title()
    if title_key:
        keys.append(("title", title_key))
    return keys


def _build_unique_index(nodes: list[TaskNode]) -> dict[tuple[str, str], TaskNode]:
    bucket: dict[tuple[str, str], list[TaskNode]] = {}
    for node in nodes:
        for key in _semantic_keys(node):
            bucket.setdefault(key, []).append(node)
    return {key: items[0] for key, items in bucket.items() if len(items) == 1 and items[0].node_id}


def build_task_node_id(node: TaskNode, strategy: str = "TRACE_INTERFACE_NUMBER") -> str:
    strategy_code = normalize_enum_code(strategy) or "TRACE_INTERFACE_NUMBER"
    semantic_tokens = node.semantic_tokens()
    refs = [normalize_rel_path(ref) for ref in node.refs]
    title_slug = slugify(node.normalized_title() or node.task_id)
    if strategy_code == "AUTO_NUMBER":
        prefix = slugify(node.task_id.replace(".", "-"), max_length=24)
        base_parts = [node.task_id, node.normalized_title(), *refs, *semantic_tokens]
    else:
        prefix_source = semantic_tokens[0] if semantic_tokens else refs[0] if refs else node.normalized_title() or node.task_id
        prefix = slugify(prefix_source)
        base_parts = [node.normalized_title(), *semantic_tokens, *refs, *(node.checkbox_texts[:2] or [])]
    if strategy_code == "MANUAL":
        prefix = f"manual-{title_slug}"[:48]
    return f"tn-{prefix}-{short_hash(base_parts)}"


def inject_task_node_ids(task_lines: list[str], existing_task_content: str = "", strategy: str = "TRACE_INTERFACE_NUMBER") -> tuple[list[str], dict[str, str]]:
    existing_nodes = parse_task_nodes(existing_task_content)
    existing_index = _build_unique_index(existing_nodes)
    generated_nodes = parse_task_nodes("\n".join(task_lines))
    resolved: dict[str, str] = {}
    for node in generated_nodes:
        if node.node_id:
            resolved[node.task_id] = node.node_id
            continue
        reused = None
        for key in _semantic_keys(node):
            candidate = existing_index.get(key)
            if candidate:
                reused = candidate.node_id
                break
        resolved[node.task_id] = reused or build_task_node_id(node, strategy=strategy)
    annotated: list[str] = []
    for raw_line in task_lines:
        annotated.append(raw_line)
        header_match = TASK_HEADER_RE.match(raw_line)
        if not header_match:
            continue
        task_id = normalize_text(header_match.group(1))
        node_id = resolved.get(task_id)
        if node_id:
            annotated.append(f"<!-- HA_TASK_NODE_ID: {node_id} -->")
    return annotated, resolved


def read_csv_rows(csv_path: Path) -> tuple[list[str], list[dict[str, str]]]:
    with csv_path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        fieldnames = list(reader.fieldnames or [])
        rows = [{key: value or "" for key, value in row.items()} for row in reader]
    return fieldnames, rows


def write_csv_rows(csv_path: Path, fieldnames: list[str], rows: list[dict[str, str]]) -> None:
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with csv_path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key, "") for key in fieldnames})


def map_task_status_to_csv_fields(status_char: str, row: dict[str, str]) -> dict[str, str]:
    target = dict(row)
    target["dev_state"] = TASK_STATUS_TO_DEV_STATE.get(status_char, "未开始")
    target["task_status_snapshot"] = f"[{status_char}]"
    if status_char == "X":
        target["notes"] = upsert_note_token(target.get("notes", ""), "task_status", "[X]")
        target["notes"] = upsert_note_token(target.get("notes", ""), "blocked_reason", "task_execution_failed")
    elif status_char == "-":
        target["notes"] = upsert_note_token(target.get("notes", ""), "task_status", "[-]")
        target["notes"] = upsert_note_token(target.get("notes", ""), "skipped_reason", "sync_task_status_skipped")
    elif status_char == "?":
        target["notes"] = upsert_note_token(target.get("notes", ""), "task_status", "[?]")
    else:
        target["notes"] = upsert_note_token(target.get("notes", ""), "task_status", f"[{status_char}]")
    return target


def infer_task_status_from_csv_row(row: dict[str, str]) -> str:
    task_status_snapshot = normalize_text(row.get("task_status_snapshot", ""))
    if task_status_snapshot in {"[X]", "[x]"}:
        return "X"
    if task_status_snapshot == "[-]":
        return "-"
    if task_status_snapshot == "[?]":
        return "?"
    if task_status_snapshot in {"[√]", "[✓]", "[✔]", "[x]", "[X]"}:
        return "√" if task_status_snapshot != "[X]" else "X"
    note_tokens = split_note_tokens(row.get("notes", ""))
    if any(token.startswith("task_status=[X]") or token.startswith("blocked_reason=") for token in note_tokens):
        return "X"
    if any(token.startswith("task_status=[-]") or token.startswith("skipped_reason=") for token in note_tokens):
        return "-"
    if any(token.startswith("task_status=[?]") for token in note_tokens):
        return "?"
    return CSV_DEV_STATE_TO_TASK_STATUS.get(normalize_text(row.get("dev_state", "")), " ")
