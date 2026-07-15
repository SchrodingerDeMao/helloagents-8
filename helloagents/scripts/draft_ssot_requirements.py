#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from __future__ import annotations

import re
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Tuple

from draft_ssot_requirements_extract import ReqCandidate, ReqExtractor, dedupe_candidates, normalize_key
from draft_ssot_requirements_refine import refine_candidates, unique_new_texts
from draft_ssot_requirements_report import format_block_preview, print_report
from draft_ssot_requirements_trace_suggest import print_trace_suggestions
from utils import read_text, to_rel_posix, utc_now_iso


HA_REQ_LIST_BEGIN = "<!-- HA_REQ_LIST:BEGIN -->"
HA_REQ_LIST_END = "<!-- HA_REQ_LIST:END -->"

REQ_LINE_RE = re.compile(r"^\s*-\s*(?P<id>REQ-(?P<num>\d+))\b\s*:\s*(?P<desc>.*)\s*$", re.IGNORECASE)
REQ_TEMPLATE_PLACEHOLDER = "[一句话需求描述]"


@dataclass(frozen=True)
class ExistingReq:
    req_id: str
    num: int
    desc: str
    normalized_desc: str
    is_placeholder: bool


@dataclass(frozen=True)
class ParsedReqList:
    has_block: bool
    begin_idx: int
    end_idx: int
    existing: List[ExistingReq]
    has_real_reqs: bool
    max_num: int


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
    try:
        answer = input(prompt).strip().lower()
    except EOFError:
        raise SystemExit("非交互环境下必须提供 `--yes` 才能执行写入（避免脚本卡死）。") from None
    if answer not in {"y", "yes"}:
        raise SystemExit("已取消写入。")


def _split_csv(raw: str) -> List[str]:
    return [p.strip() for p in (raw or "").split(",") if p.strip()]


def _resolve_sources(package_root: Path, sources_csv: str) -> Tuple[List[Path], List[Path]]:
    extra: List[Path] = []
    for raw in _split_csv(sources_csv):
        rel = raw.replace("\\", "/").strip()
        if rel.startswith("/") or re.match(r"^[a-zA-Z]:/", rel):
            raise SystemExit(f"--sources 不允许绝对路径：{raw}")
        if ".." in rel.split("/"):
            raise SystemExit(f"--sources 不允许包含 ..：{raw}")
        p = (package_root / rel).resolve()
        try:
            p.relative_to(package_root.resolve())
        except Exception:
            raise SystemExit(f"--sources 路径越界到方案包外：{raw}")
        extra.append(p)
    missing = [p for p in extra if not p.exists()]
    present = [p for p in extra if p.exists()]
    return present, missing


def _parse_existing_req_list(requirement_source_md: str) -> ParsedReqList:
    lines = (requirement_source_md or "").splitlines()
    begin_idx = next((i for i, l in enumerate(lines) if (l or "").strip() == HA_REQ_LIST_BEGIN), -1)
    if begin_idx < 0:
        return ParsedReqList(False, -1, -1, [], False, 0)
    end_idx = next((i for i, l in enumerate(lines) if i > begin_idx and (l or "").strip() == HA_REQ_LIST_END), -1)
    if end_idx < 0 or end_idx <= begin_idx:
        return ParsedReqList(False, -1, -1, [], False, 0)

    existing: List[ExistingReq] = []
    seen_nums: set[int] = set()
    max_num = 0
    for line in lines[begin_idx + 1 : end_idx]:
        m = REQ_LINE_RE.match(line or "")
        if not m:
            continue
        req_id = (m.group("id") or "").upper()
        num = int(m.group("num") or "0")
        desc = (m.group("desc") or "").strip()
        if num in seen_nums:
            raise SystemExit(f"HA_REQ_LIST 重复 REQ 编号：{req_id}")
        seen_nums.add(num)
        max_num = max(max_num, num)
        is_placeholder = desc in {"", REQ_TEMPLATE_PLACEHOLDER}
        existing.append(
            ExistingReq(
                req_id=req_id,
                num=num,
                desc=desc,
                normalized_desc=normalize_key(desc),
                is_placeholder=is_placeholder,
            )
        )
    has_real = any((not r.is_placeholder) for r in existing)
    return ParsedReqList(True, begin_idx, end_idx, existing, has_real, max_num)


def _effective_req_mode(parsed: ParsedReqList, *, req_mode: str, init_block: bool) -> Tuple[str, str]:
    if req_mode in {"append", "replace"}:
        return req_mode, f"req-mode={req_mode}"
    if parsed.has_block and parsed.has_real_reqs:
        return "append", "auto: 已存在真实 REQ -> append"
    if parsed.has_block:
        return "replace", "auto: 仅占位符/空列表 -> replace"
    if init_block:
        return "replace", "auto: 缺少区块且允许 init -> replace"
    return "replace", "auto: 缺少区块（但未允许 init）"


def _render_req_lines(req_texts: List[str], *, start_num: int, pad: int) -> List[str]:
    lines: List[str] = []
    num = start_num
    for text in req_texts:
        rid = f"REQ-{num:0{pad}d}"
        lines.append(f"- {rid}: {text}")
        num += 1
    return lines


def _extract_current_inner_lines(requirement_source_md: str) -> List[str]:
    lines = (requirement_source_md or "").splitlines()
    begin_idx = next((i for i, l in enumerate(lines) if (l or "").strip() == HA_REQ_LIST_BEGIN), -1)
    if begin_idx < 0:
        return []
    end_idx = next((i for i, l in enumerate(lines) if i > begin_idx and (l or "").strip() == HA_REQ_LIST_END), -1)
    if end_idx < 0 or end_idx <= begin_idx:
        return []
    return lines[begin_idx + 1 : end_idx]


def _format_block_preview(inner_lines: List[str]) -> str:
    return format_block_preview(inner_lines)


def _init_ha_req_block(lines: List[str], *, inner_lines: List[str]) -> List[str]:
    updated = list(lines)
    updated.append("")
    updated.append(HA_REQ_LIST_BEGIN)
    updated.extend(inner_lines)
    updated.append(HA_REQ_LIST_END)
    updated.append("")
    return updated


def _find_ha_req_block(lines: List[str]) -> Tuple[int, int]:
    begin_idx = next((i for i, l in enumerate(lines) if (l or "").strip() == HA_REQ_LIST_BEGIN), -1)
    if begin_idx < 0:
        return -1, -1
    end_idx = next((i for i, l in enumerate(lines) if i > begin_idx and (l or "").strip() == HA_REQ_LIST_END), -1)
    if end_idx < 0 or end_idx <= begin_idx:
        return -1, -1
    return begin_idx, end_idx


def _update_ha_req_block(lines: List[str], *, new_lines: List[str], mode: str) -> List[str]:
    begin_idx, end_idx = _find_ha_req_block(lines)
    if begin_idx < 0:
        raise SystemExit("未找到 HA_REQ_LIST 区块（请补齐 BEGIN/END 标记，或使用 --req-init-block）。")
    if mode == "append":
        return lines[:end_idx] + new_lines + lines[end_idx:]
    return lines[: begin_idx + 1] + new_lines + lines[end_idx:]



def run_requirements_draft(
    *,
    project_root: Path,
    package_root: Path,
    sources_csv: str,
    req_from: str,
    req_mode: str,
    req_pad: int,
    req_max: int,
    req_init_block: bool,
    req_heading_allow: str,
    apply: bool,
    yes: bool,
) -> int:
    prd_path = package_root / "tracks/product/prd.md"
    req_source_path = package_root / "tracks/product/requirement-source.md"
    if not prd_path.exists():
        raise SystemExit(f"缺少 PRD：{to_rel_posix(prd_path.relative_to(package_root))}")
    if not req_source_path.exists():
        raise SystemExit(f"缺少文件：{to_rel_posix(req_source_path.relative_to(package_root))}")

    req_from_norm = (req_from or "prd").strip().lower()
    if req_from_norm not in {"prd", "sources"}:
        raise SystemExit(f"未知 --req-from：{req_from}（仅支持 prd,sources）")
    req_mode_norm = (req_mode or "auto").strip().lower()
    if req_mode_norm not in {"auto", "append", "replace"}:
        raise SystemExit(f"未知 --req-mode：{req_mode}（仅支持 auto,append,replace）")
    if req_pad <= 0:
        raise SystemExit("--req-pad 必须为正整数")
    if req_max <= 0:
        raise SystemExit("--req-max 必须为正整数")

    extra_sources, missing_sources = _resolve_sources(package_root, sources_csv)
    candidate_sources: List[Path] = [prd_path]
    if req_from_norm == "sources":
        candidate_sources += [
            p for p in extra_sources if p.suffix.lower() in {".md", ".mmd"} and p not in candidate_sources
        ]

    allow_re = re.compile(req_heading_allow or "", re.IGNORECASE)
    enable_tables = req_from_norm == "sources"
    extractor = ReqExtractor(allow_re=allow_re, enable_tables=enable_tables)
    extracted: List[ReqCandidate] = []
    for p in candidate_sources:
        label = to_rel_posix(p.relative_to(package_root))
        extracted += extractor.extract(read_text(p), source_label=label)
    extracted_total = len(extracted)
    unique_candidates = dedupe_candidates(extracted)
    if not unique_candidates:
        raise SystemExit("no_candidates：未抽取到候选需求条目（请检查 PRD 写法或调整 --req-heading-allow）。")

    req_source_text = read_text(req_source_path)
    parsed = _parse_existing_req_list(req_source_text)
    existing_by_norm_desc: Dict[str, str] = {}
    for r in parsed.existing:
        if r.normalized_desc and (not r.is_placeholder) and r.normalized_desc not in existing_by_norm_desc:
            existing_by_norm_desc[r.normalized_desc] = r.req_id

    effective_mode, mode_reason = _effective_req_mode(parsed, req_mode=req_mode_norm, init_block=bool(req_init_block))
    if not parsed.has_block and not req_init_block:
        snippet = _format_block_preview(["- REQ-001: ...", "- REQ-002: ..."])
        raise SystemExit(
            "未找到 HA_REQ_LIST 区块：tracks/product/requirement-source.md\n"
            "请补齐 BEGIN/END 标记（或使用 `--req-init-block` 让脚本自动补齐）：\n\n"
            + snippet
        )

    new_texts_raw, merges, discards = refine_candidates(
        unique_candidates, yes=bool(yes), existing_by_norm_desc=existing_by_norm_desc
    )
    new_texts = unique_new_texts(new_texts_raw, existing_by_norm_desc=existing_by_norm_desc)
    if effective_mode == "replace" and not new_texts:
        raise SystemExit("no_candidates_after_refine：精修后无可写入的新 REQ（replace 模式下禁止写空清单）。")

    start_num = (parsed.max_num or 0) + 1 if effective_mode == "append" else 1
    new_req_lines = _render_req_lines(new_texts, start_num=start_num, pad=req_pad)
    current_inner = _extract_current_inner_lines(req_source_text)
    preview_inner = (current_inner + new_req_lines) if effective_mode == "append" else new_req_lines

    print_report(
        project_root=project_root,
        package_root=package_root,
        candidate_sources=candidate_sources,
        missing_sources=missing_sources,
        extracted_total=extracted_total,
        unique_candidates=unique_candidates,
        merges=merges,
        discards=discards,
        effective_mode=effective_mode,
        mode_reason=mode_reason,
        new_req_lines=new_req_lines,
        preview_inner_lines=preview_inner,
        apply=apply,
        req_from=req_from_norm,
        req_mode=req_mode_norm,
        req_pad=req_pad,
        req_max=req_max,
        req_heading_allow=req_heading_allow,
    )

    if new_req_lines:
        req_id_to_desc: Dict[str, str] = {}
        for line in new_req_lines:
            m = REQ_LINE_RE.match(line or "")
            if not m:
                continue
            rid = (m.group("id") or "").upper()
            desc = (m.group("desc") or "").strip()
            if rid and rid not in req_id_to_desc:
                req_id_to_desc[rid] = desc
        print_trace_suggestions(
            package_root=package_root,
            req_pad=req_pad,
            req_id_to_desc=req_id_to_desc,
        )

    if apply and len(unique_candidates) > req_max:
        raise SystemExit(f"apply_blocked：候选条目超过 --req-max={req_max}（unique={len(unique_candidates)}）。")

    if not apply:
        print("")
        print("如需写入，请追加 `--apply`（自动化环境建议加 `--yes`）。")
        return 0

    if effective_mode == "append" and not new_req_lines:
        print("")
        print("无新增 REQ 需要写入（全部被合并/丢弃）。")
        return 0

    _confirm_apply(
        yes=bool(yes),
        prompt="确认写入 tracks/product/requirement-source.md（仅更新 HA_REQ_LIST 区块；会先备份原文件）？输入 yes 继续：",
    )

    original_lines = req_source_text.splitlines()
    if not parsed.has_block and req_init_block:
        updated_lines = _init_ha_req_block(original_lines, inner_lines=new_req_lines)
    else:
        updated_lines = _update_ha_req_block(original_lines, new_lines=new_req_lines, mode=effective_mode)
    backup = _backup_file(req_source_path)
    req_source_path.write_text("\n".join(updated_lines).rstrip() + "\n", encoding="utf-8")
    print("")
    print(f"[apply] updated: {to_rel_posix(req_source_path.relative_to(package_root))}")
    print(f"[apply] backup: {to_rel_posix(backup.relative_to(package_root))}")
    return 0
