#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import Dict, List, Tuple


HEADING_RE = re.compile(r"^(?P<hashes>#{1,6})\s+(?P<title>.+?)\s*$")
LIST_UNORDERED_RE = re.compile(r"^(?P<indent>\s*)[-*]\s+(?P<text>.+?)\s*$")
LIST_ORDERED_RE = re.compile(r"^(?P<indent>\s*)\d+[.)]\s+(?P<text>.+?)\s*$")

CODE_FENCE_RE = re.compile(r"^\s*```")
CHECKBOX_PREFIX_RE = re.compile(r"^\s*\[(?:x| )\]\s*", re.IGNORECASE)

HA_AUTO_BEGIN_RE = re.compile(r"^\s*<!--\s*HA_[^:>]+:BEGIN\b", re.IGNORECASE)
HA_AUTO_END_RE = re.compile(r"^\s*<!--\s*HA_[^:>]+:END\b", re.IGNORECASE)

PURE_LINK_RE = re.compile(r"^\s*\[[^\]]+\]\([^)]+\)\s*$")
PURE_IMAGE_RE = re.compile(r"^\s*!\[[^\]]*\]\([^)]+\)\s*$")

DENY_HEADINGS_RE = re.compile(r"(变更记录|changelog|典型流程|happy\s*path|typical\s*flow|pre-mortem|预演失败)", re.IGNORECASE)

REQ_TEMPLATE_PLACEHOLDER = "[一句话需求描述]"
PLACEHOLDER_CANDIDATE_TOKENS = {"TODO", "TBD", "待定", REQ_TEMPLATE_PLACEHOLDER}

MAX_REQ_DESC_LEN = 120

PIPE_TABLE_SEP_LINE_RE = re.compile(r"^[\s\|\-:]+$")
PIPE_TABLE_SEP_CELL_RE = re.compile(r"^\s*:?-{3,}:?\s*$")

REQ_TABLE_COL_NAME = "需求"


@dataclass
class ReqCandidate:
    text: str
    normalized: str
    source: str
    heading_path: str
    original_text: str
    was_truncated: bool
    duplicate_count: int = 0


def normalize_key(text: str) -> str:
    value = unicodedata.normalize("NFKC", (text or "").strip())
    value = value.lower()
    value = re.sub(r"\s+", " ", value)
    value = re.sub(r"[`~!@#$%^&*()_\-+=\[\]{}\\|;:'\",.<>/?，。；：？！、（）【】《》“”‘’…·—]+", "", value)
    return value.strip()


def is_placeholder_candidate(text: str) -> bool:
    v = (text or "").strip()
    if not v:
        return True
    if v.upper() in PLACEHOLDER_CANDIDATE_TOKENS:
        return True
    if v == REQ_TEMPLATE_PLACEHOLDER:
        return True
    return False


def is_pure_link_or_image(text: str) -> bool:
    v = (text or "").strip()
    if not v:
        return True
    if PURE_IMAGE_RE.match(v) or PURE_LINK_RE.match(v):
        return True
    if v.startswith("http://") or v.startswith("https://"):
        return True
    return False


def dedupe_candidates(candidates: List[ReqCandidate]) -> List[ReqCandidate]:
    counts: Dict[str, int] = {}
    for c in candidates:
        counts[c.normalized] = counts.get(c.normalized, 0) + 1

    seen: set[str] = set()
    unique: List[ReqCandidate] = []
    for c in candidates:
        if c.normalized in seen:
            continue
        seen.add(c.normalized)
        c.duplicate_count = max(0, counts.get(c.normalized, 1) - 1)
        unique.append(c)
    return unique


def _strip_checkbox(text: str) -> str:
    return CHECKBOX_PREFIX_RE.sub("", (text or "").strip()).strip()


def _truncate_one_liner(text: str) -> Tuple[str, bool]:
    v = (text or "").strip()
    if len(v) <= MAX_REQ_DESC_LEN:
        return v, False
    return v[: MAX_REQ_DESC_LEN - 1].rstrip() + "…", True


def _heading_title(raw: str) -> str:
    title = (raw or "").strip()
    title = re.sub(r"\s+#+\s*$", "", title).strip()
    return title


def _indent_width(raw: str) -> int:
    return len((raw or "").expandtabs(4))


@dataclass
class _ListItem:
    indent: int
    text: str
    original_text: str
    source: str
    heading_path: str
    was_truncated: bool
    has_child: bool = False


class ReqExtractor:
    def __init__(self, *, allow_re: re.Pattern[str], enable_tables: bool = False) -> None:
        self._allow_re = allow_re
        self._enable_tables = enable_tables
        self._heading_stack: List[Tuple[int, str]] = []
        self._in_code_fence = False
        self._in_ha_auto = False
        self._list_stack: List[_ListItem] = []

    def extract(self, markdown: str, *, source_label: str) -> List[ReqCandidate]:
        out: List[ReqCandidate] = []
        lines = (markdown or "").splitlines()
        i = 0
        while i < len(lines):
            line = lines[i]
            if CODE_FENCE_RE.match(line.strip()):
                self._flush_list(out)
                self._in_code_fence = not self._in_code_fence
                i += 1
                continue
            if self._in_code_fence:
                i += 1
                continue

            if HA_AUTO_BEGIN_RE.match(line):
                self._flush_list(out)
                self._in_ha_auto = True
                i += 1
                continue
            if HA_AUTO_END_RE.match(line):
                self._in_ha_auto = False
                i += 1
                continue
            if self._in_ha_auto:
                i += 1
                continue

            heading = self._parse_heading(line)
            if heading is not None:
                self._flush_list(out)
                self._update_heading_stack(*heading)
                i += 1
                continue

            if self._enable_tables:
                consumed = self._maybe_parse_pipe_table(lines, i, source_label=source_label, out=out)
                if consumed > 0:
                    i += consumed
                    continue

            item = self._parse_list_item(line, source_label=source_label)
            if item is None:
                i += 1
                continue
            self._push_list_item(item, out=out)
            i += 1

        self._flush_list(out)
        return out

    def _parse_heading(self, line: str) -> Tuple[int, str] | None:
        m = HEADING_RE.match((line or "").strip())
        if not m:
            return None
        level = len(m.group("hashes") or "")
        title = _heading_title(m.group("title") or "")
        return level, title

    def _update_heading_stack(self, level: int, title: str) -> None:
        while self._heading_stack and self._heading_stack[-1][0] >= level:
            self._heading_stack.pop()
        self._heading_stack.append((level, title))

    def _heading_path(self) -> str:
        return " > ".join([t for _lvl, t in self._heading_stack if t]).strip()

    def _allowed(self) -> bool:
        if not self._heading_stack:
            return False
        titles = [t for _lvl, t in self._heading_stack if t]
        if any(DENY_HEADINGS_RE.search(t) for t in titles):
            return False
        return any(self._allow_re.search(t) for t in titles)

    def _parse_list_item(self, line: str, *, source_label: str) -> _ListItem | None:
        if not self._allowed():
            return None
        m = LIST_UNORDERED_RE.match(line or "") or LIST_ORDERED_RE.match(line or "")
        if not m:
            return None
        text_raw = _strip_checkbox((m.group("text") or "").strip())
        if is_pure_link_or_image(text_raw):
            return None
        text_one, was_truncated = _truncate_one_liner(text_raw)
        if is_placeholder_candidate(text_one):
            return None
        return _ListItem(
            indent=_indent_width(m.group("indent") or ""),
            text=text_one,
            original_text=text_raw,
            source=source_label,
            heading_path=self._heading_path(),
            was_truncated=was_truncated,
        )

    def _maybe_parse_pipe_table(
        self, lines: List[str], i: int, *, source_label: str, out: List[ReqCandidate]
    ) -> int:
        if not self._allowed():
            return 0
        if i + 1 >= len(lines):
            return 0
        header_line = lines[i]
        sep_line = lines[i + 1]
        if not _is_pipe_table_header(header_line):
            return 0
        if not _is_pipe_table_separator(sep_line):
            return 0

        header_cells = _split_pipe_row(header_line)
        if len(header_cells) < 2:
            return 0
        sep_cells = _split_pipe_row(sep_line)
        if len(sep_cells) != len(header_cells) or any(not PIPE_TABLE_SEP_CELL_RE.match(c) for c in sep_cells):
            return 0

        req_col_key = normalize_key(REQ_TABLE_COL_NAME)
        header_norm = [normalize_key(c) for c in header_cells]
        if req_col_key not in header_norm:
            return 0
        req_col_idx = header_norm.index(req_col_key)
        col_label = header_cells[req_col_idx].strip() or str(req_col_idx + 1)

        self._flush_list(out)
        j = i + 2
        while j < len(lines):
            row_line = lines[j]
            if not _is_pipe_table_row(row_line):
                break
            cells = _split_pipe_row(row_line)
            if len(cells) != len(header_cells):
                break
            raw_cell = (cells[req_col_idx] or "").strip()
            raw_cell = _normalize_table_cell(raw_cell)
            if is_pure_link_or_image(raw_cell):
                j += 1
                continue
            text_one, was_truncated = _truncate_one_liner(raw_cell)
            if is_placeholder_candidate(text_one):
                j += 1
                continue
            out.append(
                ReqCandidate(
                    text=text_one,
                    normalized=normalize_key(text_one),
                    source=f"{source_label}#table:L{j + 1} col={col_label}",
                    heading_path=self._heading_path(),
                    original_text=raw_cell,
                    was_truncated=was_truncated,
                )
            )
            j += 1

        return max(0, j - i)

    def _push_list_item(self, item: _ListItem, *, out: List[ReqCandidate]) -> None:
        while self._list_stack and item.indent <= self._list_stack[-1].indent:
            self._pop_list(out)
        if self._list_stack:
            self._list_stack[-1].has_child = True
        self._list_stack.append(item)

    def _pop_list(self, out: List[ReqCandidate]) -> None:
        item = self._list_stack.pop()
        if item.has_child:
            return
        out.append(
            ReqCandidate(
                text=item.text,
                normalized=normalize_key(item.text),
                source=item.source,
                heading_path=item.heading_path,
                original_text=item.original_text,
                was_truncated=item.was_truncated,
            )
        )

    def _flush_list(self, out: List[ReqCandidate]) -> None:
        while self._list_stack:
            self._pop_list(out)


def _is_pipe_table_row(line: str) -> bool:
    v = (line or "").strip()
    if not v:
        return False
    return v.startswith("|")


def _is_pipe_table_header(line: str) -> bool:
    if not _is_pipe_table_row(line):
        return False
    return len(_split_pipe_row(line)) >= 2


def _is_pipe_table_separator(line: str) -> bool:
    v = (line or "").strip()
    if not v:
        return False
    if not PIPE_TABLE_SEP_LINE_RE.match(v):
        return False
    return len(_split_pipe_row(v)) >= 2


def _split_pipe_row(line: str) -> List[str]:
    v = (line or "").strip()
    if v.startswith("|"):
        v = v[1:]
    if v.endswith("|"):
        v = v[:-1]
    return [c.strip() for c in v.split("|")]


def _normalize_table_cell(value: str) -> str:
    v = (value or "").strip()
    v = re.sub(r"(?i)<br\\s*/?>", " ", v)
    v = re.sub(r"\\s+", " ", v)
    return v.strip()
